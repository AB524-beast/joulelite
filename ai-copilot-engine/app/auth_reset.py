import hashlib
import secrets
import time
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from app.db import get_auth_conn
from app.mailer import send_password_reset_email
from app.security import hash_password

def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

router = APIRouter(prefix="/auth", tags=["auth"])

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16)
    new_password: str = Field(min_length=8, max_length=128)

def _issue_reset_if_exists(conn, user, email, now):
    if user is None:
        return
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_token(raw_token)
    conn.execute("UPDATE email_tokens SET used_at = ? WHERE user_id = ? AND purpose = 'reset_password' AND used_at IS NULL", (now, user["id"]))
    conn.execute("INSERT INTO email_tokens (token_hash, user_id, purpose, expires_at, used_at) VALUES (?, ?, 'reset_password', ?, NULL)", (token_hash, user["id"], now + 1800))
    conn.commit()
    send_password_reset_email(email, raw_token)

@router.post("/forgot-password", status_code=200)
def forgot_password(req: ForgotPasswordRequest, request: Request):
    _check_forgot_limits(request, req.email.strip().lower())
    email = req.email.strip().lower()
    now = int(time.time())
    with get_auth_conn() as conn:
        user = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        try:
            _issue_reset_if_exists(conn, user, email, now)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Failed to send reset email: {exc}") from exc
    return {"status": "reset_email_sent", "message": "If that account exists, a reset link has been sent."}

@router.post("/reset-password", status_code=200)
def reset_password(req: ResetPasswordRequest, request: Request):
    _check_reset_limits(request)
    now = int(time.time())
    token_hash = hash_token(req.token.strip())
    with get_auth_conn() as conn:
        row = conn.execute("SELECT user_id, expires_at, used_at FROM email_tokens WHERE token_hash = ? AND purpose = 'reset_password'", (token_hash,)).fetchone()
        if row is None or row["used_at"] is not None or row["expires_at"] < now:
            raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
        new_hash = hash_password(req.new_password)
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, row["user_id"]))
        conn.execute("UPDATE email_tokens SET used_at = ? WHERE token_hash = ?", (now, token_hash))
        conn.execute("DELETE FROM refresh_tokens WHERE user_id = ?", (row["user_id"],))
        conn.commit()
    return {"status": "password_reset"}
from app.rate_limit import enforce_rate_limit

def _check_forgot_limits(request: Request, email: str) -> None:
    ip = request.client.host if request.client else "unknown"
    enforce_rate_limit(f"forgot:ip:{ip}", limit=10, window_sec=900)
    enforce_rate_limit(f"forgot:email:{email}", limit=3, window_sec=900)

def _check_reset_limits(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    enforce_rate_limit(f"reset:ip:{ip}", limit=15, window_sec=900)

