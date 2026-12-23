import asyncio
import json
import random
import secrets
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.database import get_db
from app.core.deps import require_admin, to_object_id
from app.core.security import (
    compute_webhook_signature,
    current_period_key,
    normalize_mobile,
    utc_now,
)
from app.schemas.domain import TestGenerateEnquiryRequest, TestSimulateWebhookRequest
from app.services.allocation_engine import allocate_enquiry, retry_pending_allocations
from app.services.notification_service import retry_failed_notifications
from app.services.payment_service import (
    create_pending_subscription_payment,
    process_payment_failed_webhook,
    process_payment_success_webhook,
)

router = APIRouter(prefix="/api/admin/test", tags=["Admin Testing Tools"])


def _submit_one_enquiry(
    db: Database,
    *,
    customer_user_id: Any,
    service_id: Any,
    customer_name: str,
    mobile: str,
    city: str,
    description: str,
) -> dict[str, Any]:
    now = utc_now()
    period = current_period_key(now)
    mobile_norm = normalize_mobile(mobile)
    ref_code = f"ENQ-{period.replace('-', '')}-{secrets.token_hex(3).upper()}"
    doc = {
        "reference_code": ref_code,
        "customer_user_id": customer_user_id,
        "customer_name": customer_name,
        "mobile_number": mobile_norm,
        "mobile_normalized": mobile_norm,
        "city": city,
        "service_id": service_id,
        "description": description,
        "allocation_status": "pending",
        "allocation_reason": "Awaiting allocation",
        "assigned_provider_ids": [],
        "allocation_attempts": 0,
        "allocated_at": None,
        "period_key": period,
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = db.enquiries.insert_one(doc)
        doc["_id"] = res.inserted_id
    except DuplicateKeyError:
        return {
            "outcome": "duplicate",
            "mobile": mobile_norm,
            "error": "Duplicate enquiry rejected by MongoDB compound unique index (mobile + service).",
        }
    except Exception as exc:
        return {"outcome": "error", "mobile": mobile_norm, "error": str(exc)}

    alloc = allocate_enquiry(db, doc["_id"])
    return {
        "outcome": alloc.get("status", "pending"),
        "enquiry_id": str(doc["_id"]),
        "reference_code": ref_code,
        "mobile": mobile_norm,
        "assigned_provider_codes": [
            p.get("provider_code") for p in alloc.get("assigned_providers", [])
        ],
        "reason": alloc.get("reason"),
    }


@router.get("/state")
def get_test_state(
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    period = current_period_key()
    providers = list(db.provider_profiles.find({}).sort("provider_code", 1))
    quotas = []
    for p in providers:
        q = db.provider_quotas.find_one({"provider_id": p["_id"], "period_key": period})
        limit_v = int(q["quota_limit"]) if q else int(p.get("monthly_quota", 10))
        used_v = int(q["used_count"]) if q else 0
        quotas.append(
            {
                "id": str(p["_id"]),
                "provider_code": p.get("provider_code"),
                "business_name": p.get("business_name"),
                "is_active": bool(p.get("is_active")),
                "used_count": used_v,
                "quota_limit": limit_v,
                "remaining": max(limit_v - used_v, 0),
                "reset_count": int(q.get("reset_count", 0)) if q else 0,
            }
        )

    pending_enquiries = [
        {
            "id": str(e["_id"]),
            "reference_code": e.get("reference_code"),
            "customer_name": e.get("customer_name"),
            "mobile_number": e.get("mobile_number"),
            "allocation_reason": e.get("allocation_reason"),
            "created_at": e["created_at"].isoformat() if e.get("created_at") else None,
        }
        for e in db.enquiries.find({"allocation_status": {"$in": ["pending", "failed"]}}).sort("created_at", -1).limit(30)
    ]

    failed_notifs = db.notifications.count_documents({"delivery_status": "failed"})
    sim_setting = db.platform_settings.find_one({"key": "simulate_notification_failure"})
    last_event = db.payment_events.find_one({}, sort=[("received_at", -1)])

    return {
        "period_key": period,
        "provider_quotas": quotas,
        "pending_allocations": pending_enquiries,
        "failed_notifications_count": failed_notifs,
        "simulate_notification_failure": bool(sim_setting and sim_setting.get("value")),
        "last_payment_event": {
            "event_id": last_event.get("event_id"),
            "payment_ref": last_event.get("payment_ref"),
            "event_type": last_event.get("event_type"),
            "status": last_event.get("status"),
        }
        if last_event
        else None,
    }


@router.post("/generate-enquiries")
async def test_generate_enquiries(
    payload: TestGenerateEnquiryRequest,
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    """Fire 1, 10, or 20 SIMULTANEOUS enquiries through the real transactional allocation engine."""
    service_oid = to_object_id(payload.service_id, "service ID")
    service = db.services.find_one({"_id": service_oid})
    if not service:
        raise HTTPException(status_code=404, detail="Service not found.")

    # Attribute test enquiries to the demo customer if present, else admin
    demo_customer = db.users.find_one({"role": "customer"}, {"_id": 1})
    owner_uid = demo_customer["_id"] if demo_customer else current_user["_id"]

    # Build unique mobiles (or use custom_mobile / intentionally repeat some if include_duplicates=True)
    base_prefix = str(random.randint(70000, 99999))
    custom_mob_norm = normalize_mobile(payload.custom_mobile or "")
    jobs = []
    for i in range(payload.count):
        if custom_mob_norm and len(custom_mob_norm) >= 10:
            mobile = custom_mob_norm
        elif payload.include_duplicates and i >= 2 and i % 4 == 0:
            mobile = f"{base_prefix}{str(0).zfill(5)}"
        else:
            mobile = f"{base_prefix}{str(i).zfill(5)}"
        jobs.append(
            {
                "customer_name": f"{payload.prefix} #{i + 1}",
                "mobile": mobile,
                "city": payload.city,
                "description": f"Automated concurrency test enquiry #{i + 1} for {service['name']}.",
            }
        )

    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=min(payload.count, 20)) as pool:
        tasks = [
            loop.run_in_executor(
                pool,
                lambda j=job: _submit_one_enquiry(
                    db,
                    customer_user_id=owner_uid,
                    service_id=service_oid,
                    customer_name=j["customer_name"],
                    mobile=j["mobile"],
                    city=j["city"],
                    description=j["description"],
                ),
            )
            for job in jobs
        ]
        results = await asyncio.gather(*tasks)

    allocated = [r for r in results if r.get("outcome") == "allocated"]
    pending = [r for r in results if r.get("outcome") == "pending"]
    duplicates = [r for r in results if r.get("outcome") == "duplicate"]
    errors = [r for r in results if r.get("outcome") == "error"]

    provider_counts: dict[str, int] = {}
    for r in allocated:
        for code in r.get("assigned_provider_codes", []):
            provider_counts[code] = provider_counts.get(code, 0) + 1

    period = current_period_key()
    quotas = []
    for p in db.provider_profiles.find({}).sort("provider_code", 1):
        q = db.provider_quotas.find_one({"provider_id": p["_id"], "period_key": period})
        limit_v = int(q["quota_limit"]) if q else int(p.get("monthly_quota", 10))
        used_v = int(q["used_count"]) if q else 0
        quotas.append(
            {
                "provider_code": p.get("provider_code"),
                "business_name": p.get("business_name"),
                "used_count": used_v,
                "quota_limit": limit_v,
                "remaining": max(limit_v - used_v, 0),
            }
        )

    return {
        "summary": {
            "total_requests": len(results),
            "successful_enquiries": len(allocated) + len(pending),
            "duplicate_submissions": len(duplicates),
            "successful_allocations": len(allocated),
            "pending_allocations": len(pending),
            "errors": len(errors),
        },
        "provider_distribution": provider_counts,
        "remaining_quotas": quotas,
        "details": results,
    }


@router.post("/simulate-webhook")
def test_simulate_webhook(
    payload: TestSimulateWebhookRequest,
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    """
    Exercise the real HMAC-SHA256 webhook verification & idempotency pipeline
    server-side WITHOUT ever exposing WEBHOOK_SECRET to the browser.
    """
    action = payload.action

    if action == "duplicate_last":
        last_ev = db.payment_events.find_one({}, sort=[("received_at", -1)])
        if not last_ev:
            raise HTTPException(
                status_code=400,
                detail="No previous payment webhook event found. Simulate a success or failed payment first.",
            )
        body_dict = last_ev.get("payload") or {
            "event_id": last_ev["event_id"],
            "payment_ref": last_ev["payment_ref"],
        }
        raw = json.dumps(body_dict).encode("utf-8")
        sig = compute_webhook_signature(raw)
        if last_ev.get("event_type") == "payment_failed":
            res = process_payment_failed_webhook(db, raw_body=raw, signature_header=sig, payload=body_dict)
        else:
            res = process_payment_success_webhook(db, raw_body=raw, signature_header=sig, payload=body_dict)
        return {"action": action, "http_status": 200, "result": res}

    # Resolve or create a pending payment
    payment_ref = payload.payment_ref
    if not payment_ref:
        if payload.provider_id:
            provider_oid = to_object_id(payload.provider_id, "provider ID")
        else:
            first_p = db.provider_profiles.find_one({}, sort=[("provider_code", 1)])
            if not first_p:
                raise HTTPException(status_code=404, detail="No providers available.")
            provider_oid = first_p["_id"]
        pay_doc = create_pending_subscription_payment(
            db,
            provider_id=provider_oid,
            initiated_by_user_id=current_user["_id"],
        )
        payment_ref = pay_doc["payment_ref"]

    event_id = payload.event_id or f"evt_{secrets.token_hex(6)}"
    body_dict = {
        "event_id": event_id,
        "payment_ref": payment_ref,
        "reason": "Simulated card decline" if action == "failed" else None,
    }
    raw = json.dumps(body_dict).encode("utf-8")

    if action == "invalid_signature":
        bad_sig = compute_webhook_signature(raw, secret="tampered-wrong-secret-key")
        try:
            process_payment_success_webhook(db, raw_body=raw, signature_header=bad_sig, payload=body_dict)
        except HTTPException as exc:
            return {
                "action": action,
                "http_status": exc.status_code,
                "rejected_correctly": exc.status_code == 401,
                "detail": exc.detail,
                "payment_ref": payment_ref,
                "event_id": event_id,
            }
        return {"action": action, "rejected_correctly": False}

    valid_sig = compute_webhook_signature(raw)
    if action == "failed":
        res = process_payment_failed_webhook(db, raw_body=raw, signature_header=valid_sig, payload=body_dict)
    else:
        res = process_payment_success_webhook(db, raw_body=raw, signature_header=valid_sig, payload=body_dict)
    return {"action": action, "http_status": 200, "result": res}


@router.post("/retry-allocations")
def test_retry_allocations(
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    return retry_pending_allocations(db)


@router.post("/retry-notifications")
def test_retry_notifications(
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    return retry_failed_notifications(db)


@router.post("/run-suite")
def run_application_diagnostics(
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    """Run live diagnostic checks across database, indexes, services, providers, and security."""
    from app.core.database import get_health_status
    from app.core.security import verify_webhook_signature

    checks = []

    # 1. Database & Transactions
    health = get_health_status()
    checks.append(
        {
            "name": "MongoDB Connection & Transactions",
            "passed": bool(health.get("connected") and health.get("transactions_supported")),
            "detail": (
                f"Connected to {health.get('database')} (replica_set={health.get('replica_set')})"
                if health.get("connected")
                else f"Disconnected: {health.get('error', 'unknown')}"
            ),
        }
    )

    # 2. Required Unique Indexes
    enq_indexes = {idx.get("name") for idx in db.enquiries.list_indexes()}
    user_indexes = {idx.get("name") for idx in db.users.list_indexes()}
    pay_indexes = {idx.get("name") for idx in db.payment_events.list_indexes()}
    idx_ok = (
        "uniq_enquiry_mobile_service" in enq_indexes
        and "uniq_users_email" in user_indexes
        and "uniq_payment_event_id" in pay_indexes
    )
    checks.append(
        {
            "name": "Database Uniqueness Indexes",
            "passed": idx_ok,
            "detail": "Email, mobile+service, and payment event_id unique indexes present."
            if idx_ok
            else "Missing one or more required unique indexes.",
        }
    )

    # 3. Services Configured in DB
    active_services = db.services.count_documents({"is_active": True})
    checks.append(
        {
            "name": "Active Services in Database",
            "passed": active_services > 0,
            "detail": f"{active_services} active service(s) configured in MongoDB."
            if active_services > 0
            else "No active services yet. Create services in Admin -> Services.",
        }
    )

    # 4. Active Providers & Period Quotas
    active_providers = db.provider_profiles.count_documents({"is_active": True, "approval_status": "approved"})
    period = current_period_key()
    quotas_count = db.provider_quotas.count_documents({"period_key": period})
    checks.append(
        {
            "name": f"Active Providers & Quotas ({period})",
            "passed": active_providers > 0,
            "detail": f"{active_providers} active approved provider(s), {quotas_count} period quota record(s).",
        }
    )

    # 5. Webhook HMAC Signature Verification
    sample = b'{"event_id":"diag_evt","payment_ref":"PAY-DIAG"}'
    valid_sig = compute_webhook_signature(sample)
    bad_sig = compute_webhook_signature(sample, secret="wrong-secret")
    hmac_ok = verify_webhook_signature(sample, valid_sig) and not verify_webhook_signature(sample, bad_sig)
    checks.append(
        {
            "name": "Payment Webhook HMAC-SHA256 Security",
            "passed": hmac_ok,
            "detail": "Valid signatures accepted and tampered signatures rejected."
            if hmac_ok
            else "HMAC signature verification check failed.",
        }
    )

    # 6. Pending & Notification Health
    pending_enq = db.enquiries.count_documents({"allocation_status": {"$in": ["pending", "failed"]}})
    failed_notif = db.notifications.count_documents({"delivery_status": "failed"})
    checks.append(
        {
            "name": "Allocation & Notification Queue Health",
            "passed": pending_enq == 0 and failed_notif == 0,
            "detail": f"{pending_enq} pending allocation(s), {failed_notif} failed notification(s).",
        }
    )

    passed_count = sum(1 for c in checks if c["passed"])
    return {
        "total": len(checks),
        "passed": passed_count,
        "failed": len(checks) - passed_count,
        "checks": checks,
    }
