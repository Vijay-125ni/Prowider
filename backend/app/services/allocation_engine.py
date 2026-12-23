import logging
from typing import Any, Optional
from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.core.database import run_in_transaction
from app.core.security import current_period_key, utc_now
from app.services.events import event_broker
from app.services.notification_service import (
    create_admin_notifications_in_tx,
    create_notification_in_tx,
    deliver_notifications_batch,
)

logger = logging.getLogger(__name__)


class AllocationPendingError(Exception):
    """Raised inside a transaction to cleanly roll back partial quota updates."""

    def __init__(self, reason: str, details: Optional[dict[str, Any]] = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.details = details or {}


def _order_optional_from_cursor(
    optional_ids: list[ObjectId],
    last_provider_id: Optional[ObjectId],
    cursor_index: int,
) -> list[ObjectId]:
    """Return optional provider IDs rotated fairly starting strictly AFTER last_provider_id."""
    if not optional_ids:
        return []
    n = len(optional_ids)
    start_idx = 0
    if last_provider_id is not None:
        try:
            start_idx = (optional_ids.index(last_provider_id) + 1) % n
        except ValueError:
            start_idx = cursor_index % n
    else:
        start_idx = cursor_index % n
    return optional_ids[start_idx:] + optional_ids[:start_idx]


def ensure_provider_quota_doc(
    db: Database,
    provider_id: ObjectId,
    period_key: str,
    default_limit: int,
    session: Any = None,
) -> dict[str, Any]:
    now = utc_now()
    doc = db.provider_quotas.find_one_and_update(
        {"provider_id": provider_id, "period_key": period_key},
        {
            "$setOnInsert": {
                "provider_id": provider_id,
                "period_key": period_key,
                "quota_limit": default_limit,
                "used_count": 0,
                "reset_count": 0,
                "subscription_id": None,
                "last_reset_event_id": None,
                "created_at": now,
                "updated_at": now,
            }
        },
        upsert=True,
        return_document=ReturnDocument.AFTER,
        session=session,
    )
    return doc


def _mark_enquiry_pending(
    db: Database,
    enquiry_id: ObjectId,
    reason: str,
    details: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    now = utc_now()
    notification_ids: list[ObjectId] = []

    def _tx(session: Any) -> dict[str, Any]:
        enquiry = db.enquiries.find_one_and_update(
            {"_id": enquiry_id, "allocation_status": {"$ne": "allocated"}},
            {
                "$set": {
                    "allocation_status": "pending",
                    "allocation_reason": reason,
                    "allocation_details": details or {},
                    "updated_at": now,
                },
                "$inc": {"allocation_attempts": 1},
            },
            return_document=ReturnDocument.AFTER,
            session=session,
        )
        if not enquiry:
            existing = db.enquiries.find_one({"_id": enquiry_id}, session=session)
            return existing or {}

        admin_notifs = create_admin_notifications_in_tx(
            db,
            session,
            title="Enquiry Pending Allocation",
            message=f"{enquiry.get('reference_code', '')} could not be allocated: {reason}",
            category="lead_allocation_pending",
            enquiry_id=enquiry_id,
            enquiry_reference=enquiry.get("reference_code"),
            metadata={"reason": reason, "service_id": str(enquiry.get("service_id"))},
        )
        for n in admin_notifs:
            notification_ids.append(n["_id"])
        return enquiry

    try:
        updated = run_in_transaction(_tx)
    except Exception:
        updated = (
            db.enquiries.find_one_and_update(
                {"_id": enquiry_id, "allocation_status": {"$ne": "allocated"}},
                {
                    "$set": {
                        "allocation_status": "pending",
                        "allocation_reason": reason,
                        "updated_at": now,
                    },
                    "$inc": {"allocation_attempts": 1},
                },
                return_document=ReturnDocument.AFTER,
            )
            or {}
        )

    if notification_ids:
        deliver_notifications_batch(db, notification_ids)

    event_broker.publish(
        "lead_allocation_pending",
        {
            "enquiry_id": str(enquiry_id),
            "reference_code": updated.get("reference_code"),
            "service_id": str(updated.get("service_id")) if updated.get("service_id") else None,
            "reason": reason,
        },
        target_roles={"admin"},
    )
    return {
        "status": "pending",
        "enquiry_id": str(enquiry_id),
        "reason": reason,
        "assigned_provider_ids": [],
        "assigned_providers": [],
    }


def allocate_enquiry(db: Database, enquiry_id: ObjectId) -> dict[str, Any]:
    """
    Atomically distribute an enquiry to EXACTLY `service.required_providers` (default 3)
    unique eligible providers using:
      - DB-driven mandatory & optional provider mappings from `provider_services`
      - Persistent rotation state in `allocation_rotations`
      - Period-specific conditional quota increments in `provider_quotas`
      - MongoDB multi-document ACID transactions with write-conflict retry
      - Persistent notifications created inside the transaction, delivered AFTER commit
    """
    # Pre-ensure quota docs exist outside the snapshot transaction only for active providers
    # mapped to this enquiry's service (prevents unnecessary upsert contention in txn).
    initial_enq = db.enquiries.find_one({"_id": enquiry_id})
    if not initial_enq:
        return {"status": "failed", "reason": "Enquiry not found", "enquiry_id": str(enquiry_id)}
    if initial_enq.get("allocation_status") == "allocated":
        return {
            "status": "allocated",
            "already_allocated": True,
            "enquiry_id": str(enquiry_id),
            "assigned_provider_ids": [str(p) for p in initial_enq.get("assigned_provider_ids", [])],
        }

    period_key = initial_enq.get("period_key") or current_period_key()
    service_id = initial_enq["service_id"]

    # Pre-ensure rotation doc & quota docs for mapped providers so snapshot txn updates existing docs cleanly
    db.allocation_rotations.update_one(
        {"service_id": service_id},
        {
            "$setOnInsert": {
                "service_id": service_id,
                "last_provider_id": None,
                "cursor_index": 0,
                "round_count": 0,
                "lock_version": 0,
                "created_at": utc_now(),
                "updated_at": utc_now(),
            }
        },
        upsert=True,
    )
    mapped_rows = list(db.provider_services.find({"service_id": service_id}, {"provider_id": 1}))
    mapped_pids = [r["provider_id"] for r in mapped_rows]
    if mapped_pids:
        for prof in db.provider_profiles.find({"_id": {"$in": mapped_pids}}, {"_id": 1, "monthly_quota": 1}):
            ensure_provider_quota_doc(
                db,
                prof["_id"],
                period_key,
                int(prof.get("monthly_quota", 10)),
            )

    post_commit_payload: dict[str, Any] = {}

    def _tx(session: Any) -> dict[str, Any]:
        now = utc_now()
        enquiry = db.enquiries.find_one({"_id": enquiry_id}, session=session)
        if not enquiry:
            raise AllocationPendingError("Enquiry record not found.")
        if enquiry.get("allocation_status") == "allocated":
            return {
                "status": "allocated",
                "already_allocated": True,
                "enquiry_id": str(enquiry_id),
                "assigned_provider_ids": [str(p) for p in enquiry.get("assigned_provider_ids", [])],
            }

        service = db.services.find_one({"_id": service_id}, session=session)
        if not service or not service.get("is_active", False):
            raise AllocationPendingError("Requested service is inactive or unavailable.")

        required_count = int(service.get("required_providers", 3))

        # Acquire serializable write lock on this service's rotation doc INSIDE transaction
        # so 20+ concurrent requests queue cleanly via WiredTiger write-conflict retry.
        rotation_doc = db.allocation_rotations.find_one_and_update(
            {"service_id": service_id},
            {"$inc": {"lock_version": 1}, "$set": {"updated_at": now}},
            return_document=ReturnDocument.AFTER,
            session=session,
        )
        if not rotation_doc:
            raise AllocationPendingError("Allocation rotation state is unavailable.")

        mappings = list(
            db.provider_services.find(
                {"service_id": service_id, "is_active": True},
                session=session,
            ).sort([("priority", 1), ("provider_id", 1)])
        )
        if not mappings:
            raise AllocationPendingError("No active providers are mapped to this service.")

        mandatory_mappings = [m for m in mappings if m.get("is_mandatory")]
        optional_mappings = [m for m in mappings if not m.get("is_mandatory")]

        if len(mandatory_mappings) > required_count:
            raise AllocationPendingError(
                f"Service configuration error: {len(mandatory_mappings)} mandatory providers exceed required {required_count}."
            )

        # Fetch all candidate provider profiles inside the transaction snapshot
        all_pids = list({m["provider_id"] for m in mappings})
        profiles = {
            p["_id"]: p
            for p in db.provider_profiles.find({"_id": {"$in": all_pids}}, session=session)
        }

        selected_entries: list[dict[str, Any]] = []
        selected_set: set[ObjectId] = set()
        quota_snapshots: list[dict[str, Any]] = []

        # 1) Mandatory providers MUST ALL be active, approved, and have quota >= 1 remaining
        for m in mandatory_mappings:
            pid = m["provider_id"]
            prof = profiles.get(pid)
            if not prof:
                raise AllocationPendingError(f"Mandatory provider record missing ({pid}).")
            pname = prof.get("business_name") or prof.get("provider_code") or str(pid)
            if not prof.get("is_active") or prof.get("approval_status") != "approved":
                raise AllocationPendingError(
                    f"Mandatory provider '{pname}' is currently inactive or pending approval.",
                    {"provider_id": str(pid), "provider_code": prof.get("provider_code")},
                )
            quota_doc = db.provider_quotas.find_one_and_update(
                {
                    "provider_id": pid,
                    "period_key": period_key,
                    "$expr": {"$lt": ["$used_count", "$quota_limit"]},
                },
                {"$inc": {"used_count": 1}, "$set": {"updated_at": now}},
                return_document=ReturnDocument.AFTER,
                session=session,
            )
            if quota_doc is None:
                raise AllocationPendingError(
                    f"Mandatory provider '{pname}' has exhausted monthly lead quota for {period_key}.",
                    {"provider_id": str(pid), "provider_code": prof.get("provider_code")},
                )
            selected_entries.append(
                {
                    "provider_id": pid,
                    "profile": prof,
                    "assignment_role": "mandatory",
                    "rotation_position": None,
                    "quota_used": quota_doc["used_count"],
                    "quota_limit": quota_doc["quota_limit"],
                }
            )
            selected_set.add(pid)
            quota_snapshots.append(
                {
                    "provider_id": str(pid),
                    "provider_code": prof.get("provider_code"),
                    "used_count": quota_doc["used_count"],
                    "quota_limit": quota_doc["quota_limit"],
                    "remaining": quota_doc["quota_limit"] - quota_doc["used_count"],
                }
            )

        # 2) Select optional providers via persistent round-robin rotation
        needed_optional = required_count - len(selected_entries)
        optional_ids = [m["provider_id"] for m in optional_mappings if m["provider_id"] not in selected_set]
        rotated_ids = _order_optional_from_cursor(
            optional_ids,
            rotation_doc.get("last_provider_id"),
            int(rotation_doc.get("cursor_index", 0)),
        )

        selected_optional_ids: list[ObjectId] = []
        for idx, pid in enumerate(rotated_ids):
            if len(selected_optional_ids) >= needed_optional:
                break
            prof = profiles.get(pid)
            if not prof or not prof.get("is_active") or prof.get("approval_status") != "approved":
                continue
            quota_doc = db.provider_quotas.find_one_and_update(
                {
                    "provider_id": pid,
                    "period_key": period_key,
                    "$expr": {"$lt": ["$used_count", "$quota_limit"]},
                },
                {"$inc": {"used_count": 1}, "$set": {"updated_at": now}},
                return_document=ReturnDocument.AFTER,
                session=session,
            )
            if quota_doc is None:
                continue
            selected_optional_ids.append(pid)
            selected_entries.append(
                {
                    "provider_id": pid,
                    "profile": prof,
                    "assignment_role": "optional",
                    "rotation_position": idx + 1,
                    "quota_used": quota_doc["used_count"],
                    "quota_limit": quota_doc["quota_limit"],
                }
            )
            selected_set.add(pid)
            quota_snapshots.append(
                {
                    "provider_id": str(pid),
                    "provider_code": prof.get("provider_code"),
                    "used_count": quota_doc["used_count"],
                    "quota_limit": quota_doc["quota_limit"],
                    "remaining": quota_doc["quota_limit"] - quota_doc["used_count"],
                }
            )

        if len(selected_entries) != required_count:
            raise AllocationPendingError(
                f"Insufficient eligible optional providers with remaining quota "
                f"(needed {needed_optional}, available {len(selected_optional_ids)}).",
                {
                    "required": required_count,
                    "mandatory_selected": len(mandatory_mappings),
                    "optional_selected": len(selected_optional_ids),
                },
            )

        # 3) Update persistent rotation state strictly inside the transaction
        if selected_optional_ids:
            last_opt_id = selected_optional_ids[-1]
            next_cursor = (
                (optional_ids.index(last_opt_id) + 1) % len(optional_ids)
                if last_opt_id in optional_ids
                else 0
            )
            db.allocation_rotations.update_one(
                {"service_id": service_id},
                {
                    "$set": {
                        "last_provider_id": last_opt_id,
                        "cursor_index": next_cursor,
                        "updated_at": now,
                    },
                    "$inc": {"round_count": 1},
                },
                session=session,
            )

        # 4) Insert all 3 lead assignments atomically
        assignment_docs = []
        for entry in selected_entries:
            assignment_docs.append(
                {
                    "enquiry_id": enquiry_id,
                    "provider_id": entry["provider_id"],
                    "service_id": service_id,
                    "period_key": period_key,
                    "assignment_role": entry["assignment_role"],
                    "rotation_position": entry["rotation_position"],
                    "status": "new",
                    "assigned_at": now,
                    "created_at": now,
                    "updated_at": now,
                }
            )
        db.lead_assignments.insert_many(assignment_docs, session=session)

        assigned_pids = [e["provider_id"] for e in selected_entries]
        db.enquiries.update_one(
            {"_id": enquiry_id},
            {
                "$set": {
                    "allocation_status": "allocated",
                    "allocation_reason": None,
                    "allocation_details": {},
                    "assigned_provider_ids": assigned_pids,
                    "allocated_at": now,
                    "updated_at": now,
                },
                "$inc": {"allocation_attempts": 1},
            },
            session=session,
        )

        # 5) Create persistent notifications INSIDE the transaction
        notification_ids: list[ObjectId] = []
        ref = enquiry.get("reference_code")
        service_name = service.get("name", "Service")

        for entry in selected_entries:
            prof = entry["profile"]
            n_doc = create_notification_in_tx(
                db,
                session,
                recipient_user_id=prof["user_id"],
                recipient_role="provider",
                title=f"New Lead Assigned ({service_name})",
                message=(
                    f"Reference {ref} in {enquiry.get('city', 'your area')} has been assigned to you "
                    f"({entry['assignment_role']} allocation). Quota remaining: "
                    f"{entry['quota_limit'] - entry['quota_used']}/{entry['quota_limit']}."
                ),
                category="lead_assigned",
                enquiry_id=enquiry_id,
                enquiry_reference=ref,
                metadata={
                    "service_name": service_name,
                    "city": enquiry.get("city"),
                    "assignment_role": entry["assignment_role"],
                    "quota_remaining": entry["quota_limit"] - entry["quota_used"],
                },
            )
            notification_ids.append(n_doc["_id"])

        cust_notif = create_notification_in_tx(
            db,
            session,
            recipient_user_id=enquiry["customer_user_id"],
            recipient_role="customer",
            title="Service Providers Assigned",
            message=(
                f"Your enquiry {ref} for {service_name} has been matched with "
                f"{required_count} verified providers."
            ),
            category="lead_assigned",
            enquiry_id=enquiry_id,
            enquiry_reference=ref,
            metadata={"service_name": service_name, "provider_count": required_count},
        )
        notification_ids.append(cust_notif["_id"])

        admin_notifs = create_admin_notifications_in_tx(
            db,
            session,
            title="Lead Distributed Successfully",
            message=(
                f"{ref} ({service_name}) assigned to "
                f"{', '.join(e['profile'].get('provider_code', 'P') for e in selected_entries)}."
            ),
            category="lead_assigned",
            enquiry_id=enquiry_id,
            enquiry_reference=ref,
            metadata={"provider_codes": [e["profile"].get("provider_code") for e in selected_entries]},
        )
        notification_ids.extend(n["_id"] for n in admin_notifs)

        assigned_summary = [
            {
                "provider_id": str(e["provider_id"]),
                "provider_code": e["profile"].get("provider_code"),
                "business_name": e["profile"].get("business_name"),
                "assignment_role": e["assignment_role"],
                "quota_used": e["quota_used"],
                "quota_limit": e["quota_limit"],
            }
            for e in selected_entries
        ]

        post_commit_payload["notification_ids"] = notification_ids
        post_commit_payload["assigned_summary"] = assigned_summary
        post_commit_payload["quota_snapshots"] = quota_snapshots
        post_commit_payload["reference_code"] = ref
        post_commit_payload["service_name"] = service_name
        post_commit_payload["city"] = enquiry.get("city")
        post_commit_payload["customer_user_id"] = str(enquiry["customer_user_id"])

        return {
            "status": "allocated",
            "already_allocated": False,
            "enquiry_id": str(enquiry_id),
            "reference_code": ref,
            "assigned_provider_ids": [str(p) for p in assigned_pids],
            "assigned_providers": assigned_summary,
        }

    try:
        result = run_in_transaction(_tx)
    except AllocationPendingError as pending_exc:
        return _mark_enquiry_pending(db, enquiry_id, pending_exc.reason, pending_exc.details)
    except PyMongoError as exc:
        logger.exception("MongoDB transaction error during allocation of %s: %s", enquiry_id, exc)
        return _mark_enquiry_pending(
            db,
            enquiry_id,
            f"Database transaction error during allocation: {type(exc).__name__}",
        )

    # POST-COMMIT (completely independent from allocation!)
    if not result.get("already_allocated"):
        nids = post_commit_payload.get("notification_ids", [])
        if nids:
            deliver_notifications_batch(db, nids)

        assigned_pids_str = set(result.get("assigned_provider_ids", []))
        # Role-scoped SSE updates (never leak customer PII to unrelated providers!)
        for item in post_commit_payload.get("assigned_summary", []):
            event_broker.publish(
                "lead_assigned",
                {
                    "enquiry_id": str(enquiry_id),
                    "reference_code": post_commit_payload.get("reference_code"),
                    "service_name": post_commit_payload.get("service_name"),
                    "city": post_commit_payload.get("city"),
                    "assignment_role": item["assignment_role"],
                    "quota_used": item["quota_used"],
                    "quota_limit": item["quota_limit"],
                },
                target_provider_ids={item["provider_id"]},
            )
            event_broker.publish(
                "quota_updated",
                {
                    "provider_id": item["provider_id"],
                    "provider_code": item["provider_code"],
                    "period_key": period_key,
                    "used_count": item["quota_used"],
                    "quota_limit": item["quota_limit"],
                    "remaining": item["quota_limit"] - item["quota_used"],
                },
                target_provider_ids={item["provider_id"]},
                target_roles={"admin"},
            )

        event_broker.publish(
            "lead_assigned",
            {
                "enquiry_id": str(enquiry_id),
                "reference_code": post_commit_payload.get("reference_code"),
                "service_name": post_commit_payload.get("service_name"),
                "assigned_provider_ids": list(assigned_pids_str),
                "provider_codes": [i["provider_code"] for i in post_commit_payload.get("assigned_summary", [])],
            },
            target_roles={"admin"},
            target_user_ids={post_commit_payload["customer_user_id"]} if post_commit_payload.get("customer_user_id") else set(),
        )

    return result


def retry_pending_allocations(db: Database, *, limit: int = 50) -> dict[str, Any]:
    pending_docs = list(
        db.enquiries.find({"allocation_status": {"$in": ["pending", "failed"]}})
        .sort("created_at", 1)
        .limit(limit)
    )
    allocated = 0
    still_pending = 0
    results = []
    for doc in pending_docs:
        res = allocate_enquiry(db, doc["_id"])
        results.append(res)
        if res.get("status") == "allocated":
            allocated += 1
        else:
            still_pending += 1
    return {
        "attempted": len(pending_docs),
        "allocated": allocated,
        "still_pending": still_pending,
        "results": results,
    }
