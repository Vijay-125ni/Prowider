from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo.database import Database

from app.core.database import get_db
from app.core.deps import get_current_user, serialize_doc, to_object_id
from app.core.security import utc_now
from app.services.events import event_broker

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("")
def list_my_notifications(
    unread_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    query: dict[str, Any] = {"recipient_user_id": current_user["_id"]}
    if unread_only:
        query["is_read"] = False

    unread_count = db.notifications.count_documents(
        {"recipient_user_id": current_user["_id"], "is_read": False}
    )
    total = db.notifications.count_documents(query)
    docs = list(
        db.notifications.find(query)
        .sort("created_at", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return {
        "notifications": [serialize_doc(d) for d in docs],
        "unread_count": unread_count,
        "pagination": {"page": page, "page_size": page_size, "total": total},
    }


@router.patch("/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    oid = to_object_id(notification_id, "notification ID")
    now = utc_now()
    res = db.notifications.update_one(
        {"_id": oid, "recipient_user_id": current_user["_id"]},
        {"$set": {"is_read": True, "read_at": now, "updated_at": now}},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Notification not found.")

    unread = db.notifications.count_documents(
        {"recipient_user_id": current_user["_id"], "is_read": False}
    )
    event_broker.publish(
        "notification_updated",
        {"notification_id": notification_id, "is_read": True, "unread_count": unread},
        target_user_ids={str(current_user["_id"])},
    )
    return {"message": "Notification marked as read.", "unread_count": unread}


@router.patch("/read-all")
def mark_all_notifications_read(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    now = utc_now()
    res = db.notifications.update_many(
        {"recipient_user_id": current_user["_id"], "is_read": False},
        {"$set": {"is_read": True, "read_at": now, "updated_at": now}},
    )
    event_broker.publish(
        "notification_updated",
        {"all_read": True, "unread_count": 0},
        target_user_ids={str(current_user["_id"])},
    )
    return {"message": "All notifications marked as read.", "updated_count": res.modified_count, "unread_count": 0}
