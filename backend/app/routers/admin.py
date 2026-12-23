from datetime import timedelta
from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_admin, serialize_doc, to_object_id
from app.core.security import current_period_key, hash_password, normalize_email, normalize_mobile, slugify, utc_now
from app.schemas.domain import (
    AdminCreateProviderRequest,
    AdminCreateServiceRequest,
    AdminUpdateProviderRequest,
    AdminUpdateServiceRequest,
    UpdateSettingsRequest,
)
from app.services.allocation_engine import ensure_provider_quota_doc, retry_pending_allocations
from app.services.notification_service import deliver_notification, retry_failed_notifications

router = APIRouter(prefix="/api/admin", tags=["Administrator"])


def _enrich_provider(db: Database, prof: dict[str, Any], period: str) -> dict[str, Any]:
    doc = serialize_doc(prof) or {}
    user = db.users.find_one({"_id": prof["user_id"]}, {"email": 1, "account_status": 1, "last_login_at": 1})
    doc["email"] = user.get("email") if user else ""
    doc["account_status"] = user.get("account_status") if user else "unknown"
    doc["last_login_at"] = user["last_login_at"].isoformat() if user and user.get("last_login_at") else None

    quota = db.provider_quotas.find_one({"provider_id": prof["_id"], "period_key": period})
    limit_val = int(quota["quota_limit"]) if quota else int(prof.get("monthly_quota", 10))
    used_val = int(quota["used_count"]) if quota else 0
    doc["quota"] = {
        "period_key": period,
        "quota_limit": limit_val,
        "used_count": used_val,
        "remaining": max(limit_val - used_val, 0),
        "reset_count": int(quota.get("reset_count", 0)) if quota else 0,
    }

    sub = db.subscriptions.find_one({"provider_id": prof["_id"], "period_key": period})
    doc["subscription_status"] = sub.get("status") if sub else "none"
    doc["total_leads"] = db.lead_assignments.count_documents({"provider_id": prof["_id"]})

    mappings = list(db.provider_services.find({"provider_id": prof["_id"]}))
    svc_ids = [m["service_id"] for m in mappings]
    svcs = {s["_id"]: s for s in db.services.find({"_id": {"$in": svc_ids}})}
    doc["services"] = [
        {
            "service_id": str(m["service_id"]),
            "service_code": svcs[m["service_id"]].get("code") if m["service_id"] in svcs else "",
            "service_name": svcs[m["service_id"]].get("name") if m["service_id"] in svcs else "",
            "is_mandatory": bool(m.get("is_mandatory")),
            "is_active": bool(m.get("is_active")),
            "priority": int(m.get("priority", 100)),
        }
        for m in mappings
    ]
    return doc


@router.get("/dashboard")
def admin_dashboard(
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    period = current_period_key()

    total_enquiries = db.enquiries.count_documents({})
    allocated_enquiries = db.enquiries.count_documents({"allocation_status": "allocated"})
    pending_allocations = db.enquiries.count_documents({"allocation_status": {"$in": ["pending", "failed"]}})
    active_providers = db.provider_profiles.count_documents({"is_active": True, "approval_status": "approved"})
    inactive_providers = db.provider_profiles.count_documents(
        {"$or": [{"is_active": False}, {"approval_status": {"$ne": "approved"}}]}
    )
    total_assigned_leads = db.lead_assignments.count_documents({})
    active_services = db.services.count_documents({"is_active": True})

    # Monthly quota consumption
    quota_docs = list(db.provider_quotas.find({"period_key": period}))
    total_quota_limit = sum(int(q.get("quota_limit", 0)) for q in quota_docs)
    total_quota_used = sum(int(q.get("used_count", 0)) for q in quota_docs)

    # Subscription stats
    active_subs = db.subscriptions.count_documents({"period_key": period, "status": "active"})
    pending_subs = db.subscriptions.count_documents({"period_key": period, "status": {"$in": ["pending_payment", "payment_failed"]}})
    succeeded_payments = list(db.payments.find({"status": "succeeded"}, {"amount": 1}))
    total_revenue = sum(int(p.get("amount", 0)) for p in succeeded_payments)

    # Notification stats
    failed_notifications = db.notifications.count_documents({"delivery_status": "failed"})

    # Provider distribution snapshot
    providers = list(db.provider_profiles.find({}).sort("provider_code", 1))
    distribution = []
    for p in providers:
        q = next((x for x in quota_docs if x["provider_id"] == p["_id"]), None)
        limit_v = int(q["quota_limit"]) if q else int(p.get("monthly_quota", 10))
        used_v = int(q["used_count"]) if q else 0
        distribution.append(
            {
                "id": str(p["_id"]),
                "provider_code": p.get("provider_code"),
                "business_name": p.get("business_name"),
                "is_active": bool(p.get("is_active")),
                "used_count": used_v,
                "quota_limit": limit_v,
                "remaining": max(limit_v - used_v, 0),
                "total_leads": db.lead_assignments.count_documents({"provider_id": p["_id"]}),
            }
        )

    # Recent activity (latest 8 enquiries)
    svcs_map = {s["_id"]: s for s in db.services.find({})}
    recent_enquiries = []
    for e in db.enquiries.find({}).sort("created_at", -1).limit(8):
        svc = svcs_map.get(e.get("service_id"))
        recent_enquiries.append(
            {
                "id": str(e["_id"]),
                "reference_code": e.get("reference_code"),
                "customer_name": e.get("customer_name"),
                "city": e.get("city"),
                "service_name": svc.get("name") if svc else "Service",
                "allocation_status": e.get("allocation_status"),
                "allocation_reason": e.get("allocation_reason"),
                "created_at": e["created_at"].isoformat() if e.get("created_at") else None,
            }
        )

    # Rotation states
    rotations = []
    p_by_id = {p["_id"]: p for p in providers}
    for r in db.allocation_rotations.find({}):
        svc = svcs_map.get(r.get("service_id"))
        last_p = p_by_id.get(r.get("last_provider_id"))
        rotations.append(
            {
                "service_id": str(r["service_id"]),
                "service_name": svc.get("name") if svc else "Service",
                "last_provider_code": last_p.get("provider_code") if last_p else None,
                "cursor_index": int(r.get("cursor_index", 0)),
                "round_count": int(r.get("round_count", 0)),
            }
        )

    return {
        "period_key": period,
        "metrics": {
            "total_enquiries": total_enquiries,
            "allocated_enquiries": allocated_enquiries,
            "pending_allocations": pending_allocations,
            "active_providers": active_providers,
            "inactive_providers": inactive_providers,
            "total_assigned_leads": total_assigned_leads,
            "active_services": active_services,
            "quota_limit": total_quota_limit,
            "quota_used": total_quota_used,
            "quota_remaining": max(total_quota_limit - total_quota_used, 0),
            "active_subscriptions": active_subs,
            "pending_subscriptions": pending_subs,
            "total_revenue_inr": total_revenue,
            "failed_notifications": failed_notifications,
        },
        "provider_distribution": distribution,
        "recent_activity": recent_enquiries,
        "rotations": rotations,
    }


@router.get("/providers")
def list_providers(
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    period = current_period_key()
    providers = list(db.provider_profiles.find({}).sort("provider_code", 1))
    return {
        "period_key": period,
        "providers": [_enrich_provider(db, p, period) for p in providers],
    }


@router.post("/providers", status_code=status.HTTP_201_CREATED)
def create_provider(
    payload: AdminCreateProviderRequest,
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    now = utc_now()
    email = normalize_email(payload.email)
    mobile_norm = normalize_mobile(payload.phone_number)
    period = current_period_key(now)

    next_num = db.provider_profiles.count_documents({}) + 1
    code = (payload.provider_code or f"P{next_num}").strip().upper()
    if db.provider_profiles.find_one({"provider_code": code}):
        raise HTTPException(status_code=409, detail=f"Provider code '{code}' already exists.")

    user_doc = {
        "full_name": payload.owner_name,
        "email": email,
        "phone_number": mobile_norm,
        "password_hash": hash_password(payload.password),
        "role": "provider",
        "account_status": "active",
        "email_verified": True,
        "created_at": now,
        "updated_at": now,
        "last_login_at": None,
    }
    try:
        u_res = db.users.insert_one(user_doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Email address already registered.")

    prof_doc = {
        "user_id": u_res.inserted_id,
        "provider_code": code,
        "business_name": payload.business_name,
        "owner_name": payload.owner_name,
        "phone_number": mobile_norm,
        "city": payload.city,
        "business_info": payload.business_info,
        "is_active": payload.is_active,
        "approval_status": payload.approval_status,
        "monthly_quota": payload.monthly_quota,
        "created_at": now,
        "updated_at": now,
    }
    p_res = db.provider_profiles.insert_one(prof_doc)
    prof_doc["_id"] = p_res.inserted_id

    for m in payload.services:
        svc_oid = to_object_id(m.service_id, "service ID")
        if db.services.find_one({"_id": svc_oid}):
            db.provider_services.update_one(
                {"provider_id": prof_doc["_id"], "service_id": svc_oid},
                {
                    "$set": {
                        "is_mandatory": m.is_mandatory,
                        "is_active": m.is_active,
                        "priority": m.priority,
                        "updated_at": now,
                    },
                    "$setOnInsert": {"created_at": now},
                },
                upsert=True,
            )

    ensure_provider_quota_doc(db, prof_doc["_id"], period, payload.monthly_quota)
    db.subscriptions.update_one(
        {"provider_id": prof_doc["_id"], "period_key": period},
        {
            "$setOnInsert": {
                "provider_id": prof_doc["_id"],
                "period_key": period,
                "plan_name": f"Standard Monthly ({payload.monthly_quota} Leads)",
                "amount": settings.SUBSCRIPTION_AMOUNT_INR,
                "currency": settings.SUBSCRIPTION_CURRENCY,
                "quota_limit": payload.monthly_quota,
                "status": "active" if payload.is_active else "pending_payment",
                "quota_reset_applied": payload.is_active,
                "period_start": now,
                "period_end": now + timedelta(days=30),
                "created_at": now,
                "updated_at": now,
            }
        },
        upsert=True,
    )

    return {
        "message": "Provider created successfully.",
        "provider": _enrich_provider(db, prof_doc, period),
    }


@router.patch("/providers/{provider_id}")
def update_provider(
    provider_id: str,
    payload: AdminUpdateProviderRequest,
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    oid = to_object_id(provider_id, "provider ID")
    prof = db.provider_profiles.find_one({"_id": oid})
    if not prof:
        raise HTTPException(status_code=404, detail="Provider not found.")

    now = utc_now()
    period = current_period_key(now)
    updates: dict[str, Any] = {"updated_at": now}
    for field in ("business_name", "owner_name", "city", "business_info", "is_active", "approval_status", "monthly_quota"):
        val = getattr(payload, field)
        if val is not None:
            updates[field] = val
    if payload.phone_number is not None:
        updates["phone_number"] = normalize_mobile(payload.phone_number)

    db.provider_profiles.update_one({"_id": oid}, {"$set": updates})

    if payload.owner_name is not None or payload.phone_number is not None:
        user_up: dict[str, Any] = {"updated_at": now}
        if payload.owner_name is not None:
            user_up["full_name"] = payload.owner_name
        if payload.phone_number is not None:
            user_up["phone_number"] = normalize_mobile(payload.phone_number)
        db.users.update_one({"_id": prof["user_id"]}, {"$set": user_up})

    if payload.monthly_quota is not None or payload.reset_current_quota_used:
        ensure_provider_quota_doc(db, oid, period, payload.monthly_quota if payload.monthly_quota is not None else int(prof.get("monthly_quota", 10)))
        q_set: dict[str, Any] = {"updated_at": now}
        if payload.monthly_quota is not None:
            q_set["quota_limit"] = payload.monthly_quota
        if payload.reset_current_quota_used:
            q_set["used_count"] = 0
        db.provider_quotas.update_one({"provider_id": oid, "period_key": period}, {"$set": q_set})

    if payload.services is not None:
        keep_ids = []
        for m in payload.services:
            svc_oid = to_object_id(m.service_id, "service ID")
            keep_ids.append(svc_oid)
            db.provider_services.update_one(
                {"provider_id": oid, "service_id": svc_oid},
                {
                    "$set": {
                        "is_mandatory": m.is_mandatory,
                        "is_active": m.is_active,
                        "priority": m.priority,
                        "updated_at": now,
                    },
                    "$setOnInsert": {"created_at": now},
                },
                upsert=True,
            )
        db.provider_services.delete_many({"provider_id": oid, "service_id": {"$nin": keep_ids}})

    fresh = db.provider_profiles.find_one({"_id": oid}) or prof
    return {
        "message": "Provider updated successfully.",
        "provider": _enrich_provider(db, fresh, period),
    }


@router.get("/services")
def list_services(
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    services = list(db.services.find({}).sort("code", 1))
    providers_by_id = {p["_id"]: p for p in db.provider_profiles.find({})}
    out = []
    for svc in services:
        doc = serialize_doc(svc) or {}
        mappings = list(
            db.provider_services.find({"service_id": svc["_id"]}).sort([("priority", 1)])
        )
        doc["mandatory_providers"] = []
        doc["optional_providers"] = []
        for m in mappings:
            p = providers_by_id.get(m["provider_id"])
            if not p:
                continue
            item = {
                "provider_id": str(m["provider_id"]),
                "provider_code": p.get("provider_code"),
                "business_name": p.get("business_name"),
                "is_active": bool(m.get("is_active")) and bool(p.get("is_active")),
            }
            if m.get("is_mandatory"):
                doc["mandatory_providers"].append(item)
            else:
                doc["optional_providers"].append(item)
        doc["total_enquiries"] = db.enquiries.count_documents({"service_id": svc["_id"]})
        rot = db.allocation_rotations.find_one({"service_id": svc["_id"]})
        if rot:
            last_p = providers_by_id.get(rot.get("last_provider_id"))
            doc["rotation"] = {
                "last_provider_code": last_p.get("provider_code") if last_p else None,
                "cursor_index": int(rot.get("cursor_index", 0)),
                "round_count": int(rot.get("round_count", 0)),
            }
        else:
            doc["rotation"] = {"last_provider_code": None, "cursor_index": 0, "round_count": 0}
        out.append(doc)
    return {"services": out}


@router.post("/services", status_code=status.HTTP_201_CREATED)
def create_service(
    payload: AdminCreateServiceRequest,
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    now = utc_now()
    base_slug = slugify(payload.name)
    code = (payload.code or base_slug.replace("-", "_")).strip().lower()
    doc = {
        "code": code,
        "name": payload.name.strip(),
        "slug": base_slug,
        "description": payload.description.strip(),
        "icon": payload.icon.strip(),
        "required_providers": payload.required_providers,
        "is_active": payload.is_active,
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = db.services.insert_one(doc)
        doc["_id"] = res.inserted_id
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="A service with this code or name already exists.")

    db.allocation_rotations.update_one(
        {"service_id": doc["_id"]},
        {
            "$setOnInsert": {
                "service_id": doc["_id"],
                "last_provider_id": None,
                "cursor_index": 0,
                "round_count": 0,
                "lock_version": 0,
                "created_at": now,
                "updated_at": now,
            }
        },
        upsert=True,
    )
    return {"message": "Service created.", "service": serialize_doc(doc)}


@router.patch("/services/{service_id}")
def update_service(
    service_id: str,
    payload: AdminUpdateServiceRequest,
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    oid = to_object_id(service_id, "service ID")
    svc = db.services.find_one({"_id": oid})
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found.")

    updates: dict[str, Any] = {"updated_at": utc_now()}
    if payload.name is not None:
        updates["name"] = payload.name.strip()
        updates["slug"] = slugify(payload.name)
    if payload.description is not None:
        updates["description"] = payload.description.strip()
    if payload.icon is not None:
        updates["icon"] = payload.icon.strip()
    if payload.required_providers is not None:
        updates["required_providers"] = payload.required_providers
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active

    try:
        db.services.update_one({"_id": oid}, {"$set": updates})
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Service slug conflict with another service.")

    fresh = db.services.find_one({"_id": oid})
    return {"message": "Service updated.", "service": serialize_doc(fresh)}


@router.get("/leads")
def list_all_leads(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    service_id: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    query: dict[str, Any] = {}
    if status_filter and status_filter != "all":
        query["allocation_status"] = status_filter
    if service_id and service_id != "all":
        query["service_id"] = to_object_id(service_id, "service ID")
    if search and search.strip():
        rx = {"$regex": search.strip(), "$options": "i"}
        query["$or"] = [
            {"customer_name": rx},
            {"mobile_number": rx},
            {"city": rx},
            {"reference_code": rx},
        ]

    total = db.enquiries.count_documents(query)
    enquiries = list(
        db.enquiries.find(query)
        .sort("created_at", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    svcs_map = {s["_id"]: s for s in db.services.find({})}
    provs_map = {p["_id"]: p for p in db.provider_profiles.find({}, {"business_name": 1, "provider_code": 1})}

    items = []
    for e in enquiries:
        doc = serialize_doc(e) or {}
        svc = svcs_map.get(e.get("service_id"))
        doc["service_name"] = svc.get("name") if svc else "Service"
        assignments = list(db.lead_assignments.find({"enquiry_id": e["_id"]}))
        doc["assignments"] = [
            {
                "id": str(a["_id"]),
                "provider_id": str(a["provider_id"]),
                "provider_code": provs_map[a["provider_id"]].get("provider_code") if a["provider_id"] in provs_map else "?",
                "business_name": provs_map[a["provider_id"]].get("business_name") if a["provider_id"] in provs_map else "Unknown",
                "assignment_role": a.get("assignment_role"),
                "rotation_position": a.get("rotation_position"),
                "assigned_at": a["assigned_at"].isoformat() if a.get("assigned_at") else None,
            }
            for a in assignments
        ]
        items.append(doc)

    return {
        "leads": items,
        "pagination": {"page": page, "page_size": page_size, "total": total},
    }


@router.post("/leads/retry-pending")
def admin_retry_pending(
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    return retry_pending_allocations(db)


@router.get("/subscriptions")
def list_subscriptions(
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    provs_map = {p["_id"]: p for p in db.provider_profiles.find({}, {"business_name": 1, "provider_code": 1})}
    subs = []
    for s in db.subscriptions.find({}).sort([("period_key", -1), ("updated_at", -1)]):
        p = provs_map.get(s.get("provider_id"))
        doc = serialize_doc(s) or {}
        doc["provider_code"] = p.get("provider_code") if p else "?"
        doc["business_name"] = p.get("business_name") if p else "Unknown"
        subs.append(doc)

    payments = []
    for pay in db.payments.find({}).sort("created_at", -1).limit(100):
        p = provs_map.get(pay.get("provider_id"))
        doc = serialize_doc(pay) or {}
        doc["provider_code"] = p.get("provider_code") if p else "?"
        doc["business_name"] = p.get("business_name") if p else "Unknown"
        payments.append(doc)

    events = [serialize_doc(ev) for ev in db.payment_events.find({}).sort("received_at", -1).limit(100)]
    return {"subscriptions": subs, "payments": payments, "payment_events": events}


@router.get("/notifications")
def list_admin_notifications(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    query: dict[str, Any] = {}
    if status_filter and status_filter != "all":
        query["delivery_status"] = status_filter
    total = db.notifications.count_documents(query)
    docs = list(
        db.notifications.find(query)
        .sort("created_at", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    users_map = {u["_id"]: u for u in db.users.find({}, {"email": 1, "full_name": 1, "role": 1})}
    items = []
    for d in docs:
        item = serialize_doc(d) or {}
        u = users_map.get(d.get("recipient_user_id"))
        item["recipient_email"] = u.get("email") if u else ""
        item["recipient_name"] = u.get("full_name") if u else ""
        items.append(item)

    logs = [
        serialize_doc(l)
        for l in db.notification_logs.find({}).sort("attempted_at", -1).limit(80)
    ]
    summary = {
        "total": db.notifications.count_documents({}),
        "delivered": db.notifications.count_documents({"delivery_status": "delivered"}),
        "failed": db.notifications.count_documents({"delivery_status": "failed"}),
        "pending": db.notifications.count_documents({"delivery_status": "pending"}),
    }
    return {
        "notifications": items,
        "logs": logs,
        "summary": summary,
        "pagination": {"page": page, "page_size": page_size, "total": total},
    }


@router.post("/notifications/retry-failed")
def admin_retry_notifications(
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    return retry_failed_notifications(db)


@router.post("/notifications/{notification_id}/retry")
def admin_retry_single_notification(
    notification_id: str,
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    oid = to_object_id(notification_id, "notification ID")
    return deliver_notification(db, oid, force_fail=False)


@router.get("/settings")
def get_admin_settings(
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    rows = list(db.platform_settings.find({}))
    out = {r["key"]: r["value"] for r in rows}
    return {
        "settings": {
            "simulate_notification_failure": bool(out.get("simulate_notification_failure", False)),
            "default_monthly_quota": int(out.get("default_monthly_quota", settings.DEFAULT_MONTHLY_QUOTA)),
            "subscription_amount_inr": int(out.get("subscription_amount_inr", settings.SUBSCRIPTION_AMOUNT_INR)),
        }
    }


@router.patch("/settings")
def update_admin_settings(
    payload: UpdateSettingsRequest,
    current_user: dict[str, Any] = Depends(require_admin),
    db: Database = Depends(get_db),
):
    now = utc_now()
    updates: dict[str, Any] = {}
    if payload.simulate_notification_failure is not None:
        updates["simulate_notification_failure"] = payload.simulate_notification_failure
    if payload.default_monthly_quota is not None:
        updates["default_monthly_quota"] = payload.default_monthly_quota
    if payload.subscription_amount_inr is not None:
        updates["subscription_amount_inr"] = payload.subscription_amount_inr

    for k, v in updates.items():
        db.platform_settings.update_one(
            {"key": k},
            {"$set": {"value": v, "updated_at": now}},
            upsert=True,
        )
    return {"message": "Platform settings updated.", "updated": updates}
