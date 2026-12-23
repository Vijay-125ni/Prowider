from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from bson import ObjectId
from fastapi import Depends, HTTPException, Request, status
import jwt
from pymongo.database import Database

from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_opaque_token,
    hash_token,
    utc_now,
)


def to_object_id(value: str, label: str = "ID") -> ObjectId:
    try:
        return ObjectId(value)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {label} format.",
        )


def serialize_doc(doc: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if doc is None:
        return None
    out: dict[str, Any] = {}
    for k, v in doc.items():
        if k == "password_hash":
            continue
        if isinstance(v, ObjectId):
            out["id" if k == "_id" else k] = str(v)
        elif isinstance(v, datetime):
            if v.tzinfo is None:
                v = v.replace(tzinfo=timezone.utc)
            out[k] = v.isoformat()
        elif isinstance(v, list):
            out[k] = [
                str(i) if isinstance(i, ObjectId)
                else serialize_doc(i) if isinstance(i, dict)
                else i.isoformat() if isinstance(i, datetime)
                else i
                for i in v
            ]
        elif isinstance(v, dict):
            out[k] = serialize_doc(v)
        else:
            out[k] = v
    return out


def create_user_session(
    db: Database,
    user: dict[str, Any],
    request: Request,
    family_id: Optional[str] = None,
) -> tuple[str, str, dict[str, Any]]:
    """Create a MongoDB-backed refresh session and return (access_token, raw_refresh, session_doc)."""
    raw_refresh = generate_opaque_token(48)
    refresh_hash = hash_token(raw_refresh)
    now = utc_now()
    expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    user_id = user["_id"]
    role = user["role"]
    provider_id: Optional[str] = None
    if role == "provider":
        prof = db.provider_profiles.find_one({"user_id": user_id}, {"_id": 1})
        if prof:
            provider_id = str(prof["_id"])

    session_doc = {
        "user_id": user_id,
        "refresh_token_hash": refresh_hash,
        "family_id": family_id or generate_opaque_token(16),
        "user_agent": (request.headers.get("user-agent") or "")[:300],
        "ip_address": (
            request.headers.get("x-forwarded-for", "").split(",")[0].strip()
            or (request.client.host if request.client else "unknown")
        ),
        "expires_at": expires_at,
        "revoked_at": None,
        "created_at": now,
        "last_used_at": now,
    }
    res = db.user_sessions.insert_one(session_doc)
    session_doc["_id"] = res.inserted_id

    access_token = create_access_token(
        user_id=str(user_id),
        role=role,
        session_id=str(res.inserted_id),
        provider_id=provider_id,
    )
    return access_token, raw_refresh, session_doc


def _extract_access_token(request: Request) -> Optional[str]:
    auth_header = request.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()
    cookie_token = request.cookies.get(settings.ACCESS_COOKIE_NAME)
    if cookie_token:
        return cookie_token
    return None


def get_current_user(
    request: Request,
    db: Database = Depends(get_db),
) -> dict[str, Any]:
    token = _extract_access_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please refresh or sign in again.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    user_id_str = payload.get("sub")
    session_id_str = payload.get("sid")
    if not user_id_str or not session_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed authentication token.",
        )

    user_oid = to_object_id(user_id_str, "user ID")
    session_oid = to_object_id(session_id_str, "session ID")

    session_doc = db.user_sessions.find_one({"_id": session_oid, "user_id": user_oid})
    if not session_doc or session_doc.get("revoked_at") is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked. Please sign in again.",
        )
    exp = session_doc.get("expires_at")
    if exp is not None:
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < utc_now():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session expired. Please sign in again.",
            )

    user = db.users.find_one({"_id": user_oid}, {"password_hash": 0})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account not found.",
        )
    if user.get("account_status") == "suspended":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been suspended. Please contact support.",
        )

    # Always use the stored role from MongoDB — NEVER trust token/frontend role blindly
    user["_session_id"] = str(session_oid)
    if user["role"] == "provider":
        prof = db.provider_profiles.find_one({"user_id": user_oid})
        user["_provider_profile"] = prof
        user["_provider_id"] = str(prof["_id"]) if prof else None
    else:
        user["_provider_profile"] = None
        user["_provider_id"] = None

    return user


def require_roles(*allowed_roles: str):
    def _checker(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if user.get("role") not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required role: {', '.join(allowed_roles)}.",
            )
        return user
    return _checker


require_customer = require_roles("customer")
require_provider = require_roles("provider")
require_admin = require_roles("admin")
