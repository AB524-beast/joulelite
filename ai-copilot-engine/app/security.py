import hashlib
import hmac
import json
import secrets
import time
import uuid
from collections import defaultdict, deque
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from app.config import settings
from app.db import get_auth_conn

_ph = PasswordHasher()
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)

def hash_password(password: str) -> str:
    return _ph.hash(password)

def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False

def new_opaque_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    digest = hmac.new(
        settings.token_pepper.encode("utf-8"),
        raw.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return raw, digest

def hash_opaque_token(raw: str) -> str:
    return hmac.new(
        settings.token_pepper.encode("utf-8"),
        raw.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

def check_rate_limit(key: str, limit: int, window_seconds: int) -> bool:
    now = time.monotonic()
    q = _rate_buckets[key]
    while q and (now - q[0]) > window_seconds:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True

def write_audit(
    action: str,
    status: str,
    user_id: str | None = None,
    tenant_code: str | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    meta: dict | None = None,
) -> None:
    conn = get_auth_conn()
    try:
        conn.execute(
            """
            INSERT INTO audit_logs (id, user_id, tenant_code, action, status, ip, user_agent, meta_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                user_id,
                tenant_code,
                action,
                status,
                ip,
                (user_agent or "")[:256],
                json.dumps(meta or {}),
                int(time.time()),
            ),
        )
        conn.commit()
    finally:
        conn.close()
