import logging
from pymongo.database import Database

from app.core.config import settings
from app.core.database import ensure_indexes
from app.core.security import hash_password, normalize_email, utc_now

logger = logging.getLogger(__name__)


def seed_database(db: Database) -> dict[str, int | str]:
    """
    Idempotently initialize MongoDB indexes, platform settings, and the
    initial Administrator account. Services and Providers are created and
    managed directly in MongoDB (via the Admin Console or database) with no
    hardcoded mock data.
    """
    ensure_indexes(db)
    now = utc_now()

    default_settings = [
        (
            "simulate_notification_failure",
            False,
            "Simulate notification delivery failures to test retry resilience",
        ),
        (
            "default_monthly_quota",
            settings.DEFAULT_MONTHLY_QUOTA,
            "Default monthly lead quota granted per subscription period",
        ),
        (
            "subscription_amount_inr",
            settings.SUBSCRIPTION_AMOUNT_INR,
            "Monthly provider subscription price (INR)",
        ),
    ]
    for key, val, desc in default_settings:
        db.platform_settings.update_one(
            {"key": key},
            {"$setOnInsert": {"key": key, "value": val, "description": desc, "updated_at": now}},
            upsert=True,
        )

    admin_email = normalize_email(settings.ADMIN_EMAIL)
    admin_created = 0
    if not db.users.find_one({"email": admin_email}):
        db.users.insert_one(
            {
                "full_name": settings.ADMIN_FULL_NAME,
                "email": admin_email,
                "phone_number": settings.ADMIN_PHONE,
                "password_hash": hash_password(settings.ADMIN_PASSWORD),
                "role": "admin",
                "account_status": "active",
                "email_verified": True,
                "created_at": now,
                "updated_at": now,
                "last_login_at": None,
            }
        )
        admin_created = 1

    summary: dict[str, int | str] = {
        "admin_created": admin_created,
        "services_in_db": db.services.count_documents({}),
        "providers_in_db": db.provider_profiles.count_documents({}),
    }
    logger.info("Database bootstrap completed: %s", summary)
    return summary
