import time
import uuid
import jwt
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field
from app.config import settings
from app.db import get_auth_conn
from app.mailer import send_verification_email
from app.rate_limit import enforce_rate_limit
from app.security import (
    check_rate_limit,
    hash_opaque_token,
    hash_password,
    new_opaque_token,
    verify_password,
    write_audit,
)

router = APIRouter(prefix="/auth", tags=["auth"])
REFRESH_COOKIE = "jl_refresh"

class SignupReq(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    tenant_code: str = Field(default="ACME_CORP")

class LoginReq(BaseModel):
    email: EmailStr
    password: str

class VerifyReq(BaseModel):
    token: str = Field(min_length=10)

class AskReq(BaseModel):
    question: str = Field(min_length=2, max_length=600)
    tenant_code: str = Field(default="ACME_CORP")

def _issue_access_token(user_id: str, email: str, verified: bool) -> str:
    now = int(time.time())
    payload = {
        "sub": user_id,
        "email": email,
        "verified": verified,
        "iat": now,
        "exp": now + settings.access_token_minutes * 60,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")

def _set_refresh_cookie(response: Response, raw_token: str) -> None:
    secure = settings.app_env == "production"
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=raw_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=settings.refresh_token_days * 86400,
        path="/auth",
    )

def _check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin not in settings.frontend_origins:
        raise HTTPException(status_code=403, detail="Invalid origin")

@router.post("/signup", status_code=201)
def signup(req: SignupReq, request: Request):
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    if not check_rate_limit(f"signup:{ip}", limit=10, window_seconds=3600):
        raise HTTPException(status_code=429, detail="Too many signup attempts")

    email = req.email.lower().strip()
    now = int(time.time())
    conn = get_auth_conn()
    try:
        tenant = conn.execute(
            "SELECT id, tenant_code FROM tenants WHERE tenant_code = ?",
            (req.tenant_code,),
        ).fetchone()
        if not tenant:
            raise HTTPException(status_code=400, detail="Unknown tenant_code")

        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            # Generic response to prevent account enumeration
            return {"status": "verification_sent", "message": "Check your email to verify your account."}

        user_id = str(uuid.uuid4())
        pw_hash = hash_password(req.password)
        raw_token, token_hash = new_opaque_token()

        conn.execute(
            "INSERT INTO users (id, email, password_hash, email_verified, created_at) VALUES (?, ?, ?, 0, ?)",
            (user_id, email, pw_hash, now),
        )
        conn.execute(
            "INSERT INTO memberships (user_id, tenant_id, role) VALUES (?, ?, 'owner')",
            (user_id, tenant["id"]),
        )
        conn.execute(
            "INSERT INTO email_tokens (token_hash, user_id, purpose, expires_at) VALUES (?, ?, 'verify_email', ?)",
            (token_hash, user_id, now + 86400),
        )
        conn.commit()
    finally:
        conn.close()

    dev_url = send_verification_email(email, raw_token)
    write_audit("auth.signup", "ok", user_id=user_id, tenant_code=req.tenant_code, ip=ip, user_agent=ua)
    out = {"status": "verification_sent", "message": "Check your email to verify your account."}
    if settings.app_env != "production" and dev_url:
        out["dev_verify_url"] = dev_url
    return out

@router.post("/verify-email")
def verify_email(req: VerifyReq, request: Request):
    ip = request.client.host if request.client else None
    token_hash = hash_opaque_token(req.token.strip())
    now = int(time.time())
    conn = get_auth_conn()
    try:
        row = conn.execute(
            """
            SELECT token_hash, user_id, expires_at, used_at
            FROM email_tokens
            WHERE token_hash = ? AND purpose = 'verify_email'
            """,
            (token_hash,),
        ).fetchone()
        if not row or row["used_at"] is not None or row["expires_at"] < now:
            raise HTTPException(status_code=400, detail="Invalid or expired verification token")

        conn.execute("UPDATE email_tokens SET used_at = ? WHERE token_hash = ?", (now, token_hash))
        conn.execute("UPDATE users SET email_verified = 1 WHERE id = ?", (row["user_id"],))
        conn.commit()
        write_audit("auth.verify_email", "ok", user_id=row["user_id"], ip=ip)
        return {"status": "verified"}
    finally:
        conn.close()

@router.post("/login")
def login(req: LoginReq, request: Request, response: Response):
    ip = request.client.host if request.client else "unknown"
    email_key = (req.email or "").strip().lower()
    enforce_rate_limit(f"login:ip:{ip}", limit=20, window_sec=900)
    if email_key:
        enforce_rate_limit(f"login:email:{email_key}", limit=8, window_sec=900)
    _check_origin(request)
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    email = req.email.lower().strip()
    if not check_rate_limit(f"login:{ip}:{email}", limit=10, window_seconds=900):
        raise HTTPException(status_code=429, detail="Too many login attempts")

    now = int(time.time())
    conn = get_auth_conn()
    try:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user or user["locked_until"] > now or not verify_password(user["password_hash"], req.password):
            if user:
                fails = user["failed_logins"] + 1
                lock_until = now + 300 if fails >= 5 else 0
                conn.execute(
                    "UPDATE users SET failed_logins = ?, locked_until = ? WHERE id = ?",
                    (fails, lock_until, user["id"]),
                )
                conn.commit()
            write_audit("auth.login", "fail", user_id=user["id"] if user else None, ip=ip, user_agent=ua)
            raise HTTPException(status_code=401, detail="Invalid credentials")

        conn.execute("UPDATE users SET failed_logins = 0, locked_until = 0 WHERE id = ?", (user["id"],))
        raw_refresh, refresh_hash = new_opaque_token()
        jti = str(uuid.uuid4())
        family_id = str(uuid.uuid4())
        conn.execute(
            """
            INSERT INTO refresh_tokens (jti, family_id, user_id, token_hash, expires_at, revoked)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            (jti, family_id, user["id"], refresh_hash, now + settings.refresh_token_days * 86400),
        )
        memberships = conn.execute(
            """
            SELECT t.tenant_code, t.name, m.role
            FROM memberships m JOIN tenants t ON t.id = m.tenant_id
            WHERE m.user_id = ?
            """,
            (user["id"],),
        ).fetchall()
        conn.commit()
    finally:
        conn.close()

    _set_refresh_cookie(response, raw_refresh)
    access_token = _issue_access_token(user["id"], user["email"], bool(user["email_verified"]))
    write_audit("auth.login", "ok", user_id=user["id"], ip=ip, user_agent=ua)
    return {
        "access_token": access_token,
        "user": {
            "id": user["id"],
            "email": user["email"],
            "email_verified": bool(user["email_verified"]),
        },
        "tenants": [dict(m) for m in memberships],
    }

@router.post("/refresh")
def refresh(request: Request, response: Response, jl_refresh: str | None = Cookie(default=None)):
    _check_origin(request)
    if not jl_refresh:
        raise HTTPException(status_code=401, detail="Missing refresh session")

    token_hash = hash_opaque_token(jl_refresh)
    now = int(time.time())
    conn = get_auth_conn()
    try:
        row = conn.execute("SELECT * FROM refresh_tokens WHERE token_hash = ?", (token_hash,)).fetchone()
        if not row or row["expires_at"] < now:
            raise HTTPException(status_code=401, detail="Invalid refresh session")
        if row["revoked"]:
            # Reuse detection: revoke entire token family
            conn.execute("UPDATE refresh_tokens SET revoked = 1 WHERE family_id = ?", (row["family_id"],))
            conn.commit()
            raise HTTPException(status_code=401, detail="Session revoked")

        conn.execute("UPDATE refresh_tokens SET revoked = 1 WHERE jti = ?", (row["jti"],))
        raw_next, next_hash = new_opaque_token()
        conn.execute(
            """
            INSERT INTO refresh_tokens (jti, family_id, user_id, token_hash, expires_at, revoked)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            (str(uuid.uuid4()), row["family_id"], row["user_id"], next_hash, now + settings.refresh_token_days * 86400),
        )
        user = conn.execute("SELECT id, email, email_verified FROM users WHERE id = ?", (row["user_id"],)).fetchone()
        conn.commit()
    finally:
        conn.close()

    _set_refresh_cookie(response, raw_next)
    return {"access_token": _issue_access_token(user["id"], user["email"], bool(user["email_verified"]))}

@router.post("/logout")
def logout(request: Request, response: Response, jl_refresh: str | None = Cookie(default=None)):
    _check_origin(request)
    if jl_refresh:
        token_hash = hash_opaque_token(jl_refresh)
        conn = get_auth_conn()
        try:
            conn.execute("UPDATE refresh_tokens SET revoked = 1 WHERE token_hash = ?", (token_hash,))
            conn.commit()
        finally:
            conn.close()
    response.delete_cookie(REFRESH_COOKIE, path="/auth")
    return {"status": "logged_out"}

def get_current_user(request: Request) -> dict:
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    token = auth.split(" ", 1)[1].strip()
    try:
        claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    if not claims.get("verified"):
        raise HTTPException(status_code=403, detail="EMAIL_NOT_VERIFIED")
    return claims

def require_tenant_membership(user_id: str, tenant_code: str) -> str:
    conn = get_auth_conn()
    try:
        row = conn.execute(
            """
            SELECT m.role
            FROM memberships m JOIN tenants t ON t.id = m.tenant_id
            WHERE m.user_id = ? AND t.tenant_code = ?
            """,
            (user_id, tenant_code),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=403, detail="Forbidden for tenant")
        return row["role"]
    finally:
        conn.close()
