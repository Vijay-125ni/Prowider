from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.core.database import get_db, get_health_status
from app.core.deps import serialize_doc

router = APIRouter(prefix="/api", tags=["Public"])


@router.get("/health")
def health_check():
    db_status = get_health_status()
    return {
        "status": "ok" if db_status["connected"] else "degraded",
        "service": "prowider-api",
        "database": db_status,
    }


@router.get("/public/services")
def list_public_services(db: Database = Depends(get_db)):
    """Return active service categories for the public landing page and registration."""
    services = list(db.services.find({"is_active": True}).sort("code", 1))
    result = []
    for svc in services:
        active_count = db.provider_services.count_documents(
            {"service_id": svc["_id"], "is_active": True}
        )
        doc = serialize_doc(svc)
        if doc:
            doc["mapped_provider_count"] = active_count
            result.append(doc)
    return {"services": result}


@router.get("/public/overview")
def public_overview(db: Database = Depends(get_db)):
    """Live aggregate counters for the public landing page (non-sensitive)."""
    services_count = db.services.count_documents({"is_active": True})
    active_providers = db.provider_profiles.count_documents(
        {"is_active": True, "approval_status": "approved"}
    )
    allocated_enquiries = db.enquiries.count_documents({"allocation_status": "allocated"})
    return {
        "active_services": services_count,
        "verified_providers": active_providers,
        "enquiries_matched": allocated_enquiries,
    }
