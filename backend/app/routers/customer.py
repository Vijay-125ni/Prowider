import secrets
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.database import get_db
from app.core.deps import require_customer, serialize_doc, to_object_id
from app.core.security import current_period_key, normalize_mobile, utc_now
from app.schemas.domain import CreateEnquiryRequest
from app.services.allocation_engine import allocate_enquiry

router = APIRouter(prefix="/api/enquiries", tags=["Customer Enquiries"])


def _enrich_enquiry(db: Database, enq: dict[str, Any], include_providers: bool = True) -> dict[str, Any]:
    doc = serialize_doc(enq) or {}
    svc = db.services.find_one({"_id": enq["service_id"]}, {"name": 1, "code": 1})
    doc["service_name"] = svc.get("name") if svc else "Unknown Service"
    doc["service_code"] = svc.get("code") if svc else ""
    if include_providers:
        assignments = list(db.lead_assignments.find({"enquiry_id": enq["_id"]}))
        pids = [a["provider_id"] for a in assignments]
        profiles = {
            p["_id"]: p
            for p in db.provider_profiles.find(
                {"_id": {"$in": pids}},
                {"business_name": 1, "city": 1, "provider_code": 1},
            )
        }
        doc["assigned_providers"] = [
            {
                "business_name": profiles[a["provider_id"]].get("business_name"),
                "city": profiles[a["provider_id"]].get("city"),
                "assigned_at": a["assigned_at"].isoformat() if a.get("assigned_at") else None,
            }
            for a in assignments
            if a["provider_id"] in profiles
        ]
    return doc


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_enquiry(
    payload: CreateEnquiryRequest,
    current_user: dict[str, Any] = Depends(require_customer),
    db: Database = Depends(get_db),
):
    service_oid = to_object_id(payload.service_id, "service ID")
    service = db.services.find_one({"_id": service_oid})
    if not service or not service.get("is_active", False):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected service is not available.",
        )

    mobile_norm = normalize_mobile(payload.mobile_number)
    if len(mobile_norm) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid 10-digit mobile number.",
        )

    now = utc_now()
    period = current_period_key(now)
    ref_code = f"ENQ-{period.replace('-', '')}-{secrets.token_hex(3).upper()}"

    enquiry_doc = {
        "reference_code": ref_code,
        "customer_user_id": current_user["_id"],
        "customer_name": payload.customer_name,
        "mobile_number": payload.mobile_number,
        "mobile_normalized": mobile_norm,
        "city": payload.city,
        "service_id": service_oid,
        "description": payload.description,
        "allocation_status": "pending",
        "allocation_reason": "Awaiting initial allocation",
        "assigned_provider_ids": [],
        "allocation_attempts": 0,
        "allocated_at": None,
        "period_key": period,
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = db.enquiries.insert_one(enquiry_doc)
        enquiry_doc["_id"] = res.inserted_id
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"An enquiry for '{service['name']}' with mobile number {mobile_norm} "
                "already exists. You may submit an enquiry for a different service."
            ),
        )

    allocation_result = allocate_enquiry(db, enquiry_doc["_id"])
    fresh = db.enquiries.find_one({"_id": enquiry_doc["_id"]}) or enquiry_doc

    return {
        "message": (
            f"Enquiry {ref_code} submitted and matched with 3 verified service providers!"
            if allocation_result.get("status") == "allocated"
            else f"Enquiry {ref_code} received and queued for provider allocation."
        ),
        "enquiry": _enrich_enquiry(db, fresh),
        "allocation": allocation_result,
    }


@router.get("/my")
def list_my_enquiries(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: dict[str, Any] = Depends(require_customer),
    db: Database = Depends(get_db),
):
    query = {"customer_user_id": current_user["_id"]}
    total = db.enquiries.count_documents(query)
    docs = list(
        db.enquiries.find(query)
        .sort("created_at", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return {
        "enquiries": [_enrich_enquiry(db, d) for d in docs],
        "pagination": {"page": page, "page_size": page_size, "total": total},
    }


@router.get("/{enquiry_id}")
def get_my_enquiry(
    enquiry_id: str,
    current_user: dict[str, Any] = Depends(require_customer),
    db: Database = Depends(get_db),
):
    oid = to_object_id(enquiry_id, "enquiry ID")
    doc = db.enquiries.find_one({"_id": oid, "customer_user_id": current_user["_id"]})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enquiry not found.")
    return {"enquiry": _enrich_enquiry(db, doc)}
