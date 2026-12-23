from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database

from app.core.database import get_db
from app.core.deps import require_provider, serialize_doc, to_object_id
from app.core.security import current_period_key

router = APIRouter(prefix="/api/providers", tags=["Provider Portal"])


def _get_provider_profile_or_404(db: Database, user: dict[str, Any]) -> dict[str, Any]:
    prof = user.get("_provider_profile") or db.provider_profiles.find_one({"user_id": user["_id"]})
    if not prof:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider business profile not found.",
        )
    return prof


@router.get("/me")
def get_provider_overview(
    current_user: dict[str, Any] = Depends(require_provider),
    db: Database = Depends(get_db),
):
    prof = _get_provider_profile_or_404(db, current_user)
    pid = prof["_id"]
    period = current_period_key()

    # Selected services
    mappings = list(db.provider_services.find({"provider_id": pid}))
    svc_ids = [m["service_id"] for m in mappings]
    svcs = {s["_id"]: s for s in db.services.find({"_id": {"$in": svc_ids}})}
    services_list = [
        {
            "id": str(m["service_id"]),
            "name": svcs[m["service_id"]].get("name"),
            "code": svcs[m["service_id"]].get("code"),
            "is_mandatory": bool(m.get("is_mandatory")),
            "is_active": bool(m.get("is_active")),
        }
        for m in mappings
        if m["service_id"] in svcs
    ]

    # Period quota
    quota = db.provider_quotas.find_one({"provider_id": pid, "period_key": period})
    quota_limit = int(quota["quota_limit"]) if quota else int(prof.get("monthly_quota", 10))
    quota_used = int(quota["used_count"]) if quota else 0

    # Total leads ever received (provider-scoped ONLY!)
    total_leads = db.lead_assignments.count_documents({"provider_id": pid})

    # Active subscription
    sub = db.subscriptions.find_one({"provider_id": pid, "period_key": period})

    # Recent leads (5)
    recent_assignments = list(
        db.lead_assignments.find({"provider_id": pid}).sort("assigned_at", -1).limit(5)
    )
    enq_ids = [a["enquiry_id"] for a in recent_assignments]
    enquiries_map = {e["_id"]: e for e in db.enquiries.find({"_id": {"$in": enq_ids}})}
    recent_leads = []
    for a in recent_assignments:
        e = enquiries_map.get(a["enquiry_id"])
        if not e:
            continue
        svc = svcs.get(a["service_id"]) or db.services.find_one({"_id": a["service_id"]})
        recent_leads.append(
            {
                "assignment_id": str(a["_id"]),
                "enquiry_id": str(e["_id"]),
                "reference_code": e.get("reference_code"),
                "customer_name": e.get("customer_name"),
                "mobile_number": e.get("mobile_number"),
                "city": e.get("city"),
                "service_name": svc.get("name") if svc else "Service",
                "description": e.get("description"),
                "assignment_role": a.get("assignment_role"),
                "assigned_at": a["assigned_at"].isoformat() if a.get("assigned_at") else None,
            }
        )

    # Recent notifications (5)
    recent_notifs = [
        serialize_doc(n)
        for n in db.notifications.find({"recipient_user_id": current_user["_id"]})
        .sort("created_at", -1)
        .limit(5)
    ]

    return {
        "profile": serialize_doc(prof),
        "services": services_list,
        "period_key": period,
        "quota": {
            "period_key": period,
            "quota_limit": quota_limit,
            "used_count": quota_used,
            "remaining": max(quota_limit - quota_used, 0),
        },
        "total_leads_received": total_leads,
        "subscription": serialize_doc(sub) if sub else None,
        "recent_leads": recent_leads,
        "recent_notifications": recent_notifs,
    }


@router.get("/me/leads")
def get_provider_leads(
    search: Optional[str] = Query(default=None),
    service_id: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    current_user: dict[str, Any] = Depends(require_provider),
    db: Database = Depends(get_db),
):
    """Strictly scoped to the authenticated provider's own assigned leads."""
    prof = _get_provider_profile_or_404(db, current_user)
    pid = prof["_id"]

    assignment_query: dict[str, Any] = {"provider_id": pid}
    if service_id:
        assignment_query["service_id"] = to_object_id(service_id, "service ID")

    # Fetch provider's assignments, filter by enquiry text if search supplied
    assignments = list(db.lead_assignments.find(assignment_query).sort("assigned_at", -1))
    enq_ids = [a["enquiry_id"] for a in assignments]
    enquiries_map = {e["_id"]: e for e in db.enquiries.find({"_id": {"$in": enq_ids}})}
    svc_ids = list({a["service_id"] for a in assignments})
    svcs_map = {s["_id"]: s for s in db.services.find({"_id": {"$in": svc_ids}})}

    search_lower = (search or "").strip().lower()
    items = []
    for a in assignments:
        e = enquiries_map.get(a["enquiry_id"])
        if not e:
            continue
        svc = svcs_map.get(a["service_id"])
        svc_name = svc.get("name") if svc else "Service"
        if search_lower:
            haystack = " ".join(
                [
                    str(e.get("customer_name", "")),
                    str(e.get("mobile_number", "")),
                    str(e.get("city", "")),
                    str(e.get("reference_code", "")),
                    str(e.get("description", "")),
                    svc_name,
                ]
            ).lower()
            if search_lower not in haystack:
                continue
        items.append(
            {
                "assignment_id": str(a["_id"]),
                "enquiry_id": str(e["_id"]),
                "reference_code": e.get("reference_code"),
                "customer_name": e.get("customer_name"),
                "mobile_number": e.get("mobile_number"),
                "city": e.get("city"),
                "service_id": str(a["service_id"]),
                "service_name": svc_name,
                "description": e.get("description"),
                "assignment_role": a.get("assignment_role"),
                "rotation_position": a.get("rotation_position"),
                "period_key": a.get("period_key"),
                "enquiry_date": e["created_at"].isoformat() if e.get("created_at") else None,
                "assigned_at": a["assigned_at"].isoformat() if a.get("assigned_at") else None,
            }
        )

    total = len(items)
    start = (page - 1) * page_size
    page_items = items[start : start + page_size]

    return {
        "leads": page_items,
        "pagination": {"page": page, "page_size": page_size, "total": total},
    }


@router.get("/me/quota")
def get_provider_quota(
    current_user: dict[str, Any] = Depends(require_provider),
    db: Database = Depends(get_db),
):
    prof = _get_provider_profile_or_404(db, current_user)
    pid = prof["_id"]
    history = [
        {
            **serialize_doc(q),
            "remaining": max(int(q.get("quota_limit", 0)) - int(q.get("used_count", 0)), 0),
        }
        for q in db.provider_quotas.find({"provider_id": pid}).sort("period_key", -1)
    ]
    current_key = current_period_key()
    current_doc = next((q for q in history if q.get("period_key") == current_key), None)
    if not current_doc:
        current_doc = {
            "period_key": current_key,
            "quota_limit": int(prof.get("monthly_quota", 10)),
            "used_count": 0,
            "remaining": int(prof.get("monthly_quota", 10)),
        }
    return {"current": current_doc, "history": history}


@router.get("/me/subscription")
def get_provider_subscription(
    current_user: dict[str, Any] = Depends(require_provider),
    db: Database = Depends(get_db),
):
    prof = _get_provider_profile_or_404(db, current_user)
    pid = prof["_id"]
    period = current_period_key()

    subs = [
        serialize_doc(s)
        for s in db.subscriptions.find({"provider_id": pid}).sort("period_key", -1)
    ]
    current_sub = next((s for s in subs if s.get("period_key") == period), None)
    payments = [
        serialize_doc(p)
        for p in db.payments.find({"provider_id": pid}).sort("created_at", -1).limit(30)
    ]
    return {
        "current_period_key": period,
        "current_subscription": current_sub,
        "subscriptions": subs,
        "payments": payments,
    }
