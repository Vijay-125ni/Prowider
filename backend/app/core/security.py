import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
import jwt
from fastapi import Response

from app.core.config import settings

# Argon2id configuration (OWASP recommended)
_ph = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def current_period_key(dt: Optional[datetime] = None) -> str:
    target = dt or utc_now()
    return target.strftime("%Y-%m")


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError, ValueError):
        return False


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_opaque_token(nbytes: int = 48) -> str:
    return secrets.token_urlsafe(nbytes)


def create_access_token(
    *,
    user_id: str,
    role: str,
    session_id: str,
    provider_id: Optional[str] = None,
) -> str:
    now = utc_now()
    exp = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": user_id,
        "role": role,
        "sid": session_id,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    if provider_id:
        payload["pid"] = provider_id
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload


def set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    domain = settings.COOKIE_DOMAIN or None
    response.set_cookie(
        key=settings.ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
        domain=domain,
    )
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
        domain=domain,
    )


def clear_auth_cookies(response: Response) -> None:
    domain = settings.COOKIE_DOMAIN or None
    response.delete_cookie(key=settings.ACCESS_COOKIE_NAME, path="/", domain=domain)
    response.delete_cookie(key=settings.REFRESH_COOKIE_NAME, path="/", domain=domain)


def compute_webhook_signature(raw_body: bytes, secret: Optional[str] = None) -> str:
    key = (secret if secret is not None else settings.WEBHOOK_SECRET).encode("utf-8")
    digest = hmac.new(key, raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_webhook_signature(raw_body: bytes, signature_header: Optional[str]) -> bool:
    if not signature_header:
        return False
    expected = compute_webhook_signature(raw_body)
    provided = signature_header.strip()
    return hmac.compare_digest(expected, provided)


def normalize_mobile(mobile: str) -> str:
    digits = re.sub(r"\D+", "", mobile or "")
    # For standard Indian / 10-digit mobile numbers, strip leading country code 91/0
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def slugify(value: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", (value or "").strip().lower()).strip("-")
    return s or "service"
