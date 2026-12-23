import json
from typing import Any
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pymongo.database import Database

from app.core.database import get_db
from app.core.deps import get_current_user, serialize_doc, to_object_id
from app.schemas.domain import SubscribeRequest
from app.services.payment_service import (
    create_pending_subscription_payment,
    process_payment_failed_webhook,
    process_payment_success_webhook,
)

router = APIRouter(prefix="/api", tags=["Subscriptions & Webhooks"])


@router.post("/subscribe", status_code=status.HTTP_201_CREATED)
def initiate_subscription(
    payload: SubscribeRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    role = current_user.get("role")
    if role == "provider":
        provider_id_str = current_user.get("_provider_id")
        if not provider_id_str:
            raise HTTPException(status_code=404, detail="Provider profile not found.")
        provider_oid = to_object_id(provider_id_str, "provider ID")
    elif role == "admin":
        if not payload.provider_id:
            raise HTTPException(status_code=400, detail="Admin must specify provider_id.")
        provider_oid = to_object_id(payload.provider_id, "provider ID")
    else:
        raise HTTPException(status_code=403, detail="Only providers or admins can initiate subscriptions.")

    payment = create_pending_subscription_payment(
        db,
        provider_id=provider_oid,
        plan_name=payload.plan_name,
        period_key=payload.period_key,
        initiated_by_user_id=current_user["_id"],
    )
    return {
        "message": "Pending payment record created. Subscription activates only after verified webhook confirmation.",
        "payment": serialize_doc(payment),
    }


@router.post("/webhook/payment-success")
async def webhook_payment_success(
    request: Request,
    x_prowider_signature: str | None = Header(default=None, alias="X-Prowider-Signature"),
    db: Database = Depends(get_db),
):
    raw_body = await request.body()
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON webhook body.")

    return process_payment_success_webhook(
        db,
        raw_body=raw_body,
        signature_header=x_prowider_signature,
        payload=payload,
    )


@router.post("/webhook/payment-failed")
async def webhook_payment_failed(
    request: Request,
    x_prowider_signature: str | None = Header(default=None, alias="X-Prowider-Signature"),
    db: Database = Depends(get_db),
):
    raw_body = await request.body()
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON webhook body.")

    return process_payment_failed_webhook(
        db,
        raw_body=raw_body,
        signature_header=x_prowider_signature,
        payload=payload,
    )
