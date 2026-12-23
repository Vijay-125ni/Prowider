import logging
import secrets
from datetime import timedelta
from typing import Any, Optional
from bson import ObjectId
from fastapi import HTTPException, status
from pymongo import ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.database import run_in_transaction
from app.core.security import current_period_key, utc_now, verify_webhook_signature
from app.services.events import event_broker
from app.services.notification_service import (
    create_admin_notifications_in_tx,
    create_notification_in_tx,
    deliver_notifications_batch,
)

logger = logging.getLogger(__name__)


def _get_default_quota_and_amount(db: Database) -> tuple[int, int]:
    quota_doc = db.platform_settings.find_one({"key": "default_monthly_quota"})
    amount_doc = db.platform_settings.find_one({"key": "subscription_amount_inr"})
    quota = int(quota_doc["value"]) if quota_doc and quota_doc.get("value") else settings.DEFAULT_MONTHLY_QUOTA
    amount = int(amount_doc["value"]) if amount_doc and amount_doc.get("value") else settings.SUBSCRIPTION_AMOUNT_INR
    return quota, amount


def create_pending_subscription_payment(
    db: Database,
    *,
    provider_id: ObjectId,
    plan_name: str = "Standard Monthly (10 Leads)",
    period_key: Optional[str] = None,
    initiated_by_user_id: Optional[ObjectId] = None,
) -> dict[str, Any]:
    prof = db.provider_profiles.find_one({"_id": provider_id})
    if not prof:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider profile not found.")

    now = utc_now()
    period = period_key or current_period_key(now)
    default_quota, amount = _get_default_quota_and_amount(db)
    payment_ref = f"PAY-{period.replace('-', '')}-{secrets.token_hex(4).upper()}"

    payment_doc = {
        "payment_ref": payment_ref,
        "provider_id": provider_id,
        "period_key": period,
        "plan_name": plan_name,
        "amount": amount,
        "currency": settings.SUBSCRIPTION_CURRENCY,
        "quota_granted": default_quota,
        "status": "pending",
        "initiated_by_user_id": initiated_by_user_id,
        "failure_reason": None,
        "created_at": now,
        "updated_at": now,
    }
    res = db.payments.insert_one(payment_doc)
    payment_doc["_id"] = res.inserted_id

    # Ensure subscription record exists for this period without prematurely activating it
    db.subscriptions.update_one(
        {"provider_id": provider_id, "period_key": period},
        {
            "$setOnInsert": {
                "provider_id": provider_id,
                "period_key": period,
                "plan_name": plan_name,
                "amount": amount,
                "currency": settings.SUBSCRIPTION_CURRENCY,
                "quota_limit": default_quota,
                "status": "pending_payment",
                "quota_reset_applied": False,
                "reset_payment_ref": None,
                "period_start": now,
                "period_end": now + timedelta(days=30),
                "activated_at": None,
                "created_at": now,
                "updated_at": now,
            }
        },
        upsert=True,
    )
    return payment_doc


def process_payment_success_webhook(
    db: Database,
    *,
    raw_body: bytes,
    signature_header: Optional[str],
    payload: dict[str, Any],
) -> dict[str, Any]:
    if not verify_webhook_signature(raw_body, signature_header):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing webhook HMAC signature.",
        )

    event_id = str(payload.get("event_id") or "").strip()
    payment_ref = str(payload.get("payment_ref") or "").strip()
    if not event_id or not payment_ref:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook payload must include 'event_id' and 'payment_ref'.",
        )

    now = utc_now()
    post_commit: dict[str, Any] = {}

    def _tx(session: Any) -> dict[str, Any]:
        # 1) Idempotency gate using unique index on payment_events.event_id
        try:
            db.payment_events.insert_one(
                {
                    "event_id": event_id,
                    "event_type": "payment_success",
                    "payment_ref": payment_ref,
                    "signature_valid": True,
                    "payload": payload,
                    "status": "processing",
                    "received_at": now,
                },
                session=session,
            )
        except DuplicateKeyError:
            return {
                "status": "already_processed",
                "idempotent": True,
                "event_id": event_id,
                "payment_ref": payment_ref,
                "message": "Duplicate webhook event ignored safely.",
            }

        # 2) Validate payment record exists
        payment = db.payments.find_one({"payment_ref": payment_ref}, session=session)
        if not payment:
            db.payment_events.update_one(
                {"event_id": event_id},
                {"$set": {"status": "failed", "error_reason": "Payment reference not found", "processed_at": now}},
                session=session,
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Payment reference '{payment_ref}' not found.",
            )

        provider_id: ObjectId = payment["provider_id"]
        period_key: str = payment["period_key"]
        quota_granted: int = int(payment.get("quota_granted", settings.DEFAULT_MONTHLY_QUOTA))

        prof = db.provider_profiles.find_one({"_id": provider_id}, session=session)
        if not prof:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider profile not found.")

        # 3) Mark payment succeeded
        db.payments.update_one(
            {"_id": payment["_id"]},
            {
                "$set": {
                    "status": "succeeded",
                    "webhook_event_id": event_id,
                    "failure_reason": None,
                    "paid_at": now,
                    "updated_at": now,
                }
            },
            session=session,
        )

        # 4) Activate subscription & reset quota EXACTLY ONCE per subscription period
        sub = db.subscriptions.find_one(
            {"provider_id": provider_id, "period_key": period_key},
            session=session,
        )
        already_reset_this_period = bool(sub and sub.get("quota_reset_applied") is True)

        if sub:
            sub = db.subscriptions.find_one_and_update(
                {"_id": sub["_id"]},
                {
                    "$set": {
                        "status": "active",
                        "quota_limit": quota_granted,
                        "activated_at": sub.get("activated_at") or now,
                        "last_payment_ref": payment_ref,
                        "last_event_id": event_id,
                        "quota_reset_applied": True,
                        "reset_payment_ref": sub.get("reset_payment_ref") or payment_ref,
                        "period_start": sub.get("period_start") or now,
                        "period_end": now + timedelta(days=30),
                        "updated_at": now,
                    }
                },
                return_document=ReturnDocument.AFTER,
                session=session,
            )
        else:
            sub_doc = {
                "provider_id": provider_id,
                "period_key": period_key,
                "plan_name": payment.get("plan_name", "Standard Monthly (10 Leads)"),
                "amount": payment.get("amount", settings.SUBSCRIPTION_AMOUNT_INR),
                "currency": payment.get("currency", settings.SUBSCRIPTION_CURRENCY),
                "quota_limit": quota_granted,
                "status": "active",
                "quota_reset_applied": True,
                "reset_payment_ref": payment_ref,
                "last_payment_ref": payment_ref,
                "last_event_id": event_id,
                "period_start": now,
                "period_end": now + timedelta(days=30),
                "activated_at": now,
                "created_at": now,
                "updated_at": now,
            }
            sub_res = db.subscriptions.insert_one(sub_doc, session=session)
            sub_doc["_id"] = sub_res.inserted_id
            sub = sub_doc

        quota_was_reset = False
        if not already_reset_this_period:
            quota_doc = db.provider_quotas.find_one_and_update(
                {"provider_id": provider_id, "period_key": period_key},
                {
                    "$set": {
                        "quota_limit": quota_granted,
                        "used_count": 0,
                        "subscription_id": sub["_id"],
                        "last_reset_event_id": event_id,
                        "quota_reset_at": now,
                        "updated_at": now,
                    },
                    "$inc": {"reset_count": 1},
                    "$setOnInsert": {"created_at": now},
                },
                upsert=True,
                return_document=ReturnDocument.AFTER,
                session=session,
            )
            quota_was_reset = True
        else:
            quota_doc = db.provider_quotas.find_one(
                {"provider_id": provider_id, "period_key": period_key},
                session=session,
            )

        # Keep profile monthly_quota aligned; activate provider if approved
        prof_update: dict[str, Any] = {"monthly_quota": quota_granted, "updated_at": now}
        if prof.get("approval_status") == "approved":
            prof_update["is_active"] = True
        db.provider_profiles.update_one({"_id": provider_id}, {"$set": prof_update}, session=session)

        db.payment_events.update_one(
            {"event_id": event_id},
            {
                "$set": {
                    "status": "processed",
                    "quota_was_reset": quota_was_reset,
                    "processed_at": now,
                }
            },
            session=session,
        )

        # Notifications inside transaction
        nids: list[ObjectId] = []
        pn = create_notification_in_tx(
            db,
            session,
            recipient_user_id=prof["user_id"],
            recipient_role="provider",
            title="Subscription Activated",
            message=(
                f"Payment {payment_ref} verified for period {period_key}. "
                + (f"Your monthly quota has been reset to {quota_granted} leads." if quota_was_reset else "Your subscription remains active (quota already reset for this period).")
            ),
            category="subscription_activated",
            metadata={"payment_ref": payment_ref, "period_key": period_key, "quota_reset": quota_was_reset},
        )
        nids.append(pn["_id"])

        ans = create_admin_notifications_in_tx(
            db,
            session,
            title="Provider Subscription Activated",
            message=f"{prof.get('business_name')} ({prof.get('provider_code')}) payment {payment_ref} succeeded. Quota reset: {quota_was_reset}.",
            category="subscription_activated",
            metadata={"provider_id": str(provider_id), "payment_ref": payment_ref},
        )
        nids.extend(a["_id"] for a in ans)

        post_commit["notification_ids"] = nids
        post_commit["provider_id"] = str(provider_id)
        post_commit["provider_code"] = prof.get("provider_code")
        post_commit["business_name"] = prof.get("business_name")
        post_commit["period_key"] = period_key
        post_commit["quota_used"] = quota_doc.get("used_count", 0) if quota_doc else 0
        post_commit["quota_limit"] = quota_doc.get("quota_limit", quota_granted) if quota_doc else quota_granted
        post_commit["quota_was_reset"] = quota_was_reset

        return {
            "status": "processed",
            "idempotent": False,
            "event_id": event_id,
            "payment_ref": payment_ref,
            "provider_id": str(provider_id),
            "period_key": period_key,
            "subscription_status": "active",
            "quota_was_reset": quota_was_reset,
            "quota_limit": post_commit["quota_limit"],
            "quota_used": post_commit["quota_used"],
        }

    result = run_in_transaction(_tx)

    if not result.get("idempotent"):
        nids = post_commit.get("notification_ids", [])
        if nids:
            deliver_notifications_batch(db, nids)
        event_broker.publish(
            "subscription_activated",
            {
                "provider_id": post_commit["provider_id"],
                "provider_code": post_commit["provider_code"],
                "business_name": post_commit["business_name"],
                "period_key": post_commit["period_key"],
                "quota_was_reset": post_commit["quota_was_reset"],
                "quota_limit": post_commit["quota_limit"],
            },
            target_provider_ids={post_commit["provider_id"]},
            target_roles={"admin"},
        )
        event_broker.publish(
            "quota_updated",
            {
                "provider_id": post_commit["provider_id"],
                "provider_code": post_commit["provider_code"],
                "period_key": post_commit["period_key"],
                "used_count": post_commit["quota_used"],
                "quota_limit": post_commit["quota_limit"],
                "remaining": post_commit["quota_limit"] - post_commit["quota_used"],
            },
            target_provider_ids={post_commit["provider_id"]},
            target_roles={"admin"},
        )
    return result


def process_payment_failed_webhook(
    db: Database,
    *,
    raw_body: bytes,
    signature_header: Optional[str],
    payload: dict[str, Any],
) -> dict[str, Any]:
    if not verify_webhook_signature(raw_body, signature_header):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing webhook HMAC signature.",
        )

    event_id = str(payload.get("event_id") or "").strip()
    payment_ref = str(payload.get("payment_ref") or "").strip()
    failure_reason = str(payload.get("reason") or "Payment declined by gateway").strip()
    if not event_id or not payment_ref:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook payload must include 'event_id' and 'payment_ref'.",
        )

    now = utc_now()
    post_commit: dict[str, Any] = {}

    def _tx(session: Any) -> dict[str, Any]:
        try:
            db.payment_events.insert_one(
                {
                    "event_id": event_id,
                    "event_type": "payment_failed",
                    "payment_ref": payment_ref,
                    "signature_valid": True,
                    "payload": payload,
                    "status": "processing",
                    "received_at": now,
                },
                session=session,
            )
        except DuplicateKeyError:
            return {
                "status": "already_processed",
                "idempotent": True,
                "event_id": event_id,
                "payment_ref": payment_ref,
            }

        payment = db.payments.find_one({"payment_ref": payment_ref}, session=session)
        if not payment:
            db.payment_events.update_one(
                {"event_id": event_id},
                {"$set": {"status": "failed", "error_reason": "Payment reference not found", "processed_at": now}},
                session=session,
            )
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment reference not found.")

        if payment.get("status") != "succeeded":
            db.payments.update_one(
                {"_id": payment["_id"]},
                {
                    "$set": {
                        "status": "failed",
                        "failure_reason": failure_reason,
                        "webhook_event_id": event_id,
                        "updated_at": now,
                    }
                },
                session=session,
            )
            db.subscriptions.update_one(
                {"provider_id": payment["provider_id"], "period_key": payment["period_key"], "status": {"$ne": "active"}},
                {"$set": {"status": "payment_failed", "last_failure_reason": failure_reason, "updated_at": now}},
                session=session,
            )

        prof = db.provider_profiles.find_one({"_id": payment["provider_id"]}, session=session)
        db.payment_events.update_one(
            {"event_id": event_id},
            {"$set": {"status": "processed", "processed_at": now}},
            session=session,
        )

        nids: list[ObjectId] = []
        if prof:
            pn = create_notification_in_tx(
                db,
                session,
                recipient_user_id=prof["user_id"],
                recipient_role="provider",
                title="Subscription Payment Failed",
                message=f"Payment {payment_ref} failed: {failure_reason}. Please retry to activate or renew.",
                category="payment_failed",
                metadata={"payment_ref": payment_ref, "reason": failure_reason},
            )
            nids.append(pn["_id"])
        ans = create_admin_notifications_in_tx(
            db,
            session,
            title="Provider Payment Failed",
            message=f"{prof.get('business_name') if prof else payment['provider_id']} payment {payment_ref} failed: {failure_reason}",
            category="payment_failed",
            metadata={"payment_ref": payment_ref, "reason": failure_reason},
        )
        nids.extend(a["_id"] for a in ans)
        post_commit["notification_ids"] = nids

        return {
            "status": "processed",
            "idempotent": False,
            "event_id": event_id,
            "payment_ref": payment_ref,
            "payment_status": "failed",
            "reason": failure_reason,
        }

    result = run_in_transaction(_tx)
    if not result.get("idempotent") and post_commit.get("notification_ids"):
        deliver_notifications_batch(db, post_commit["notification_ids"])
    return result
