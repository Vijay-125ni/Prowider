from datetime import timedelta
from fastapi import HTTPException, Request, status
from pymongo import ReturnDocument
from pymongo.database import Database

from app.core.config import settings
from app.core.security import utc_now


def enforce_rate_limit(
    db: Database,
    request: Request,
    bucket: str,
    identifier: str = "",
    max_attempts: int | None = None,
    window_seconds: int | None = None,
) -> None:
    """
    MongoDB-backed atomic fixed-window rate limiter so limits survive restarts
    and work across multiple FastAPI workers.
    """
    limit = max_attempts or settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS
    window = window_seconds or settings.AUTH_RATE_LIMIT_WINDOW_SECONDS

    client_ip = request.client.host if request.client else "unknown"
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        client_ip = forwarded.split(",")[0].strip()

    now = utc_now()
    window_slot = int(now.timestamp()) // window
    key = f"{bucket}:{client_ip}:{identifier.lower().strip()}:{window_slot}"
    expires_at = now + timedelta(seconds=window + 10)

    try:
        doc = db.rate_limits.find_one_and_update(
            {"key": key},
            {
                "$inc": {"count": 1},
                "$setOnInsert": {"expires_at": expires_at, "created_at": now},
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        if doc and doc.get("count", 0) > limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please wait a few minutes and try again.",
            )
    except HTTPException:
        raise
    except Exception:
        # Fail-open only if rate_limits index isn't ready; primary auth security still enforced
        return
