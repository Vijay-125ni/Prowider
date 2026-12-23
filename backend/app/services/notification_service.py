import logging
from typing import Any, Optional
from bson import ObjectId
from pymongo.database import Database

from app.core.config import settings
from app.core.security import utc_now
from app.services.events import event_broker

logger = logging.getLogger(__name__)


def create_notification_in_tx(
    db: Database,
    session: Any,
    *,
    recipient_user_id: ObjectId,
    recipient_role: str,
    title: str,
    message: str,
    category: str,
    enquiry_id: Optional[ObjectId] = None,
    enquiry_reference: Optional[str] = None,
    metadata: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    Create a persistent notification record inside an active MongoDB transaction.
    Delivery happens asynchronously AFTER commit so failures never roll back allocation.
    """
    now = utc_now()
    doc: dict[str, Any] = {
        "recipient_user_id": recipient_user_id,
        "recipient_role": recipient_role,
        "title": title,
        "message": message,
        "category": category,
        "enquiry_id": enquiry_id,
        "enquiry_reference": enquiry_reference,
        "metadata": metadata or {},
        "is_read": False,
        "read_at": None,
        "delivery_status": "pending",
        "retry_count": 0,
        "last_error": None,
        "created_at": now,
        "updated_at": now,
    }
    res = db.notifications.insert_one(doc, session=session)
    doc["_id"] = res.inserted_id
    return doc


def create_admin_notifications_in_tx(
    db: Database,
    session: Any,
    *,
    title: str,
    message: str,
    category: str,
    enquiry_id: Optional[ObjectId] = None,
    enquiry_reference: Optional[str] = None,
    metadata: Optional[dict[str, Any]] = None,
) -> list[dict[str, Any]]:
    admins = list(
        db.users.find(
            {"role": "admin", "account_status": {"$ne": "suspended"}},
            {"_id": 1},
            session=session,
        )
    )
    created: list[dict[str, Any]] = []
    for admin in admins:
        created.append(
            create_notification_in_tx(
                db,
                session,
                recipient_user_id=admin["_id"],
                recipient_role="admin",
                title=title,
                message=message,
                category=category,
                enquiry_id=enquiry_id,
                enquiry_reference=enquiry_reference,
                metadata=metadata,
            )
        )
    return created


def is_notification_failure_simulated(db: Database) -> bool:
    setting = db.platform_settings.find_one({"key": "simulate_notification_failure"})
    return bool(setting and setting.get("value") is True)


def deliver_notification(
    db: Database,
    notification_id: ObjectId,
    *,
    force_fail: Optional[bool] = None,
) -> dict[str, Any]:
    """
    Attempt delivery of a persistent notification independently of lead allocation.
    Always records an audit entry in `notification_logs`. Never raises into callers
    that committed business transactions.
    """
    now = utc_now()
    notif = db.notifications.find_one({"_id": notification_id})
    if not notif:
        return {"ok": False, "reason": "Notification not found"}

    should_fail = force_fail if force_fail is not None else is_notification_failure_simulated(db)
    attempt_number = int(notif.get("retry_count", 0)) + 1

    if should_fail:
        err = "Simulated downstream notification gateway timeout (allocation preserved)."
        db.notification_logs.insert_one(
            {
                "notification_id": notification_id,
                "recipient_user_id": notif["recipient_user_id"],
                "channel": "in_app_push",
                "attempt_number": attempt_number,
                "status": "failed",
                "error_reason": err,
                "attempted_at": now,
            }
        )
        db.notifications.update_one(
            {"_id": notification_id},
            {
                "$set": {
                    "delivery_status": "failed",
                    "last_error": err,
                    "retry_count": attempt_number,
                    "updated_at": now,
                }
            },
        )
        event_broker.publish(
            "notification_updated",
            {
                "notification_id": str(notification_id),
                "delivery_status": "failed",
                "retry_count": attempt_number,
                "last_error": err,
            },
            target_roles={"admin"},
        )
        return {"ok": False, "notification_id": str(notification_id), "status": "failed", "error": err}

    # Successful delivery log + status update + SSE emit
    db.notification_logs.insert_one(
        {
            "notification_id": notification_id,
            "recipient_user_id": notif["recipient_user_id"],
            "channel": "in_app_sse",
            "attempt_number": attempt_number,
            "status": "delivered",
            "error_reason": None,
            "attempted_at": now,
        }
    )
    db.notifications.update_one(
        {"_id": notification_id},
        {
            "$set": {
                "delivery_status": "delivered",
                "last_error": None,
                "delivered_at": now,
                "updated_at": now,
            }
        },
    )
    recipient_uid = str(notif["recipient_user_id"])
    event_broker.publish(
        "notification_created",
        {
            "notification_id": str(notification_id),
            "title": notif["title"],
            "message": notif["message"],
            "category": notif["category"],
            "enquiry_reference": notif.get("enquiry_reference"),
            "delivery_status": "delivered",
            "created_at": notif["created_at"].isoformat() if notif.get("created_at") else now.isoformat(),
        },
        target_user_ids={recipient_uid},
        target_roles={"admin"} if notif.get("recipient_role") == "admin" else set(),
    )
    return {"ok": True, "notification_id": str(notification_id), "status": "delivered"}


def deliver_notifications_batch(db: Database, notification_ids: list[ObjectId]) -> dict[str, int]:
    delivered = 0
    failed = 0
    for nid in notification_ids:
        try:
            res = deliver_notification(db, nid)
            if res.get("ok"):
                delivered += 1
            else:
                failed += 1
        except Exception as exc:
            failed += 1
            logger.exception("Notification delivery error for %s: %s", nid, exc)
    return {"delivered": delivered, "failed": failed}


def retry_failed_notifications(db: Database, *, limit: int = 100) -> dict[str, Any]:
    """Retry pending/failed notifications that have not exceeded max retries."""
    cursor = (
        db.notifications.find(
            {
                "delivery_status": {"$in": ["failed", "pending"]},
                "retry_count": {"$lt": settings.NOTIFICATION_MAX_RETRIES},
            }
        )
        .sort("created_at", 1)
        .limit(limit)
    )
    ids = [doc["_id"] for doc in cursor]
    if not ids:
        return {"attempted": 0, "delivered": 0, "failed": 0}
    stats = deliver_notifications_batch(db, ids)
    return {"attempted": len(ids), **stats}
