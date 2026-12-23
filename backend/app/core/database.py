import logging
import random
import time
from typing import Any, Callable, Optional, TypeVar
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database
from pymongo.errors import ConnectionFailure, OperationFailure, PyMongoError
from pymongo.read_concern import ReadConcern
from pymongo.read_preferences import ReadPreference
from pymongo.write_concern import WriteConcern

from app.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T")

_client: Optional[MongoClient] = None
_db: Optional[Database] = None
_transactions_supported: Optional[bool] = None


def get_client() -> MongoClient:
    global _client
    if _client is None:
        kwargs: dict[str, Any] = {
            "serverSelectionTimeoutMS": 5000,
            "maxPoolSize": 100,
            "minPoolSize": 5,
            "retryWrites": True,
            "tz_aware": True,
        }
        uri = settings.MONGODB_URI
        if "mongodb+srv://" in uri or "mongodb.net" in uri:
            try:
                import certifi

                kwargs["tlsCAFile"] = certifi.where()
            except ImportError:
                pass
        _client = MongoClient(uri, **kwargs)
    return _client


def get_db() -> Database:
    global _db
    if _db is None:
        _db = get_client()[settings.MONGODB_DB_NAME]
    return _db


def close_client() -> None:
    global _client, _db, _transactions_supported
    if _client is not None:
        _client.close()
    _client = None
    _db = None
    _transactions_supported = None


def check_replica_set_support() -> bool:
    """Verify MongoDB deployment supports multi-document ACID transactions."""
    global _transactions_supported
    try:
        info = get_client().admin.command("hello")
        is_rs = bool(info.get("setName")) or info.get("msg") == "isdbgrid"
        _transactions_supported = is_rs
        if not is_rs:
            logger.warning(
                "MongoDB is NOT running as a replica set or sharded cluster. "
                "Multi-document transactions will fail! Start MongoDB with --replSet rs0 "
                "or use MongoDB Atlas / docker-compose.yml."
            )
        return is_rs
    except Exception as exc:
        logger.error("Failed to inspect MongoDB topology: %s", exc)
        _transactions_supported = False
        return False


def get_health_status() -> dict[str, Any]:
    try:
        client = get_client()
        client.admin.command("ping")
        hello = client.admin.command("hello")
        is_rs = bool(hello.get("setName")) or hello.get("msg") == "isdbgrid"
        return {
            "connected": True,
            "database": settings.MONGODB_DB_NAME,
            "replica_set": hello.get("setName"),
            "transactions_supported": is_rs,
        }
    except (ConnectionFailure, PyMongoError) as exc:
        return {
            "connected": False,
            "database": settings.MONGODB_DB_NAME,
            "replica_set": None,
            "transactions_supported": False,
            "error": str(exc),
        }


def run_in_transaction(fn: Callable[[Any], T], max_retries: int = 8) -> T:
    """
    Execute `fn(session)` inside a MongoDB ACID transaction with write-conflict
    and transient transaction retry handling (exponential backoff + jitter).
    """
    client = get_client()
    attempt = 0
    while True:
        attempt += 1
        try:
            with client.start_session() as session:
                with session.start_transaction(
                    read_concern=ReadConcern("snapshot"),
                    write_concern=WriteConcern("majority"),
                    read_preference=ReadPreference.PRIMARY,
                ):
                    result = fn(session)
                return result
        except (PyMongoError, OperationFailure) as exc:
            has_transient = (
                hasattr(exc, "has_error_label")
                and (
                    exc.has_error_label("TransientTransactionError")
                    or exc.has_error_label("UnknownTransactionCommitResult")
                )
            )
            is_write_conflict = getattr(exc, "code", None) in (112, 251)
            if (has_transient or is_write_conflict) and attempt < max_retries:
                sleep_s = min(0.025 * (2 ** (attempt - 1)), 0.5) + random.uniform(0.005, 0.035)
                logger.debug(
                    "Retrying MongoDB transaction (attempt %d/%d) after %s: %s",
                    attempt,
                    max_retries,
                    type(exc).__name__,
                    exc,
                )
                time.sleep(sleep_s)
                continue
            raise


def ensure_indexes(db: Optional[Database] = None) -> None:
    """Create all unique, compound, query, and TTL indexes for Prowider."""
    if db is None:
        db = get_db()

    # Users
    db.users.create_index([("email", ASCENDING)], unique=True, name="uniq_users_email")
    db.users.create_index([("phone_number", ASCENDING)], name="idx_users_phone")
    db.users.create_index([("role", ASCENDING), ("account_status", ASCENDING)], name="idx_users_role_status")

    # Provider profiles
    db.provider_profiles.create_index([("user_id", ASCENDING)], unique=True, name="uniq_provider_user_id")
    db.provider_profiles.create_index([("provider_code", ASCENDING)], unique=True, name="uniq_provider_code")
    db.provider_profiles.create_index(
        [("is_active", ASCENDING), ("approval_status", ASCENDING)],
        name="idx_provider_eligibility",
    )

    # Services
    db.services.create_index([("code", ASCENDING)], unique=True, name="uniq_service_code")
    db.services.create_index([("slug", ASCENDING)], unique=True, name="uniq_service_slug")
    db.services.create_index([("is_active", ASCENDING)], name="idx_service_active")

    # Provider-Service mapping
    db.provider_services.create_index(
        [("provider_id", ASCENDING), ("service_id", ASCENDING)],
        unique=True,
        name="uniq_provider_service",
    )
    db.provider_services.create_index(
        [("service_id", ASCENDING), ("is_active", ASCENDING), ("is_mandatory", ASCENDING)],
        name="idx_service_providers_lookup",
    )

    # Period-specific Provider Quotas (never overwrite historical periods)
    db.provider_quotas.create_index(
        [("provider_id", ASCENDING), ("period_key", ASCENDING)],
        unique=True,
        name="uniq_provider_period_quota",
    )
    db.provider_quotas.create_index([("period_key", ASCENDING)], name="idx_quota_period")

    # Enquiries (CRITICAL duplicate prevention: mobile_normalized + service_id)
    db.enquiries.create_index(
        [("mobile_normalized", ASCENDING), ("service_id", ASCENDING)],
        unique=True,
        name="uniq_enquiry_mobile_service",
    )
    db.enquiries.create_index([("reference_code", ASCENDING)], unique=True, name="uniq_enquiry_ref")
    db.enquiries.create_index(
        [("customer_user_id", ASCENDING), ("created_at", DESCENDING)],
        name="idx_enquiry_customer",
    )
    db.enquiries.create_index(
        [("allocation_status", ASCENDING), ("created_at", DESCENDING)],
        name="idx_enquiry_status",
    )

    # Lead Assignments
    db.lead_assignments.create_index(
        [("enquiry_id", ASCENDING), ("provider_id", ASCENDING)],
        unique=True,
        name="uniq_assignment_enquiry_provider",
    )
    db.lead_assignments.create_index(
        [("provider_id", ASCENDING), ("assigned_at", DESCENDING)],
        name="idx_assignment_provider_date",
    )
    db.lead_assignments.create_index(
        [("service_id", ASCENDING), ("period_key", ASCENDING)],
        name="idx_assignment_service_period",
    )

    # Allocation Rotations (persistent rotation state per service)
    db.allocation_rotations.create_index(
        [("service_id", ASCENDING)],
        unique=True,
        name="uniq_rotation_service",
    )

    # Subscriptions
    db.subscriptions.create_index(
        [("provider_id", ASCENDING), ("period_key", ASCENDING)],
        unique=True,
        name="uniq_subscription_provider_period",
    )
    db.subscriptions.create_index([("status", ASCENDING)], name="idx_subscription_status")

    # Payments
    db.payments.create_index([("payment_ref", ASCENDING)], unique=True, name="uniq_payment_ref")
    db.payments.create_index(
        [("provider_id", ASCENDING), ("created_at", DESCENDING)],
        name="idx_payment_provider",
    )

    # Payment Events (webhook idempotency)
    db.payment_events.create_index([("event_id", ASCENDING)], unique=True, name="uniq_payment_event_id")
    db.payment_events.create_index([("payment_ref", ASCENDING)], name="idx_payment_event_ref")

    # User Sessions (TTL auto-cleanup after expiry)
    db.user_sessions.create_index([("refresh_token_hash", ASCENDING)], unique=True, name="uniq_session_token_hash")
    db.user_sessions.create_index([("user_id", ASCENDING)], name="idx_session_user")
    db.user_sessions.create_index([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl_session_expiry")

    # Password Reset Tokens (TTL auto-cleanup)
    db.password_reset_tokens.create_index([("token_hash", ASCENDING)], unique=True, name="uniq_reset_token_hash")
    db.password_reset_tokens.create_index(
        [("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl_reset_token_expiry"
    )

    # Notifications
    db.notifications.create_index(
        [("recipient_user_id", ASCENDING), ("is_read", ASCENDING), ("created_at", DESCENDING)],
        name="idx_notifications_recipient",
    )
    db.notifications.create_index(
        [("delivery_status", ASCENDING), ("retry_count", ASCENDING)],
        name="idx_notifications_retry",
    )

    # Notification Logs
    db.notification_logs.create_index(
        [("notification_id", ASCENDING), ("attempted_at", DESCENDING)],
        name="idx_notification_logs_nid",
    )

    # Platform Settings (runtime flags like simulate_notification_failure)
    db.platform_settings.create_index([("key", ASCENDING)], unique=True, name="uniq_platform_setting_key")

    # Rate Limits (TTL auto-cleanup)
    db.rate_limits.create_index([("key", ASCENDING)], unique=True, name="uniq_rate_limit_key")
    db.rate_limits.create_index([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl_rate_limit_expiry")

    logger.info("MongoDB indexes ensured successfully.")
