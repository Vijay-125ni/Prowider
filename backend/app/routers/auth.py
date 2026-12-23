from datetime import timedelta, timezone
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import (
    create_user_session,
    get_current_user,
    serialize_doc,
    to_object_id,
)
from app.core.rate_limit import enforce_rate_limit
from app.core.security import (
    clear_auth_cookies,
    current_period_key,
    generate_opaque_token,
    hash_password,
    hash_token,
    normalize_email,
    normalize_mobile,
    set_auth_cookies,
    utc_now,
    verify_password,
)
from app.schemas.auth import (
    CustomerRegisterRequest,
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    ProviderRegisterRequest,
    ResetPasswordRequest,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _build_user_response(db: Database, user: dict[str, Any]) -> dict[str, Any]:
    out = serialize_doc(
        {
            k: v
            for k, v in user.items()
            if k not in ("password_hash", "_provider_profile", "_provider_id", "_session_id")
        }
    ) or {}
    if user.get("role") == "provider":
        prof = user.get("_provider_profile")
        if prof is None:
            prof = db.provider_profiles.find_one({"user_id": user["_id"]})
        out["provider_profile"] = serialize_doc(prof) if prof else None
    else:
        out["provider_profile"] = None
    return out


@router.post("/register/customer", status_code=status.HTTP_201_CREATED)
def register_customer(
    payload: CustomerRegisterRequest,
    request: Request,
    response: Response,
    db: Database = Depends(get_db),
):
    enforce_rate_limit(db, request, "register_customer", payload.email)
    if payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )

    mobile_norm = normalize_mobile(payload.phone_number)
    if len(mobile_norm) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid 10-digit mobile number.",
        )

    if db.users.find_one({"phone_number": mobile_norm}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this phone number already exists.",
        )

    email = normalize_email(payload.email)
    now = utc_now()
    user_doc = {
        "full_name": payload.full_name,
        "email": email,
        "phone_number": mobile_norm,
        "password_hash": hash_password(payload.password),
        "role": "customer",  # Always hardcoded — never trust client role
        "account_status": "active",
        "email_verified": False,
        "created_at": now,
        "updated_at": now,
        "last_login_at": now,
    }
    try:
        res = db.users.insert_one(user_doc)
        user_doc["_id"] = res.inserted_id
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    access_token, raw_refresh, _ = create_user_session(db, user_doc, request)
    set_auth_cookies(response, access_token, raw_refresh)
    return {
        "message": "Customer account created successfully.",
        "user": _build_user_response(db, user_doc),
        "redirect_to": "/customer/dashboard",
    }


@router.post("/register/provider", status_code=status.HTTP_201_CREATED)
def register_provider(
    payload: ProviderRegisterRequest,
    request: Request,
    response: Response,
    db: Database = Depends(get_db),
):
    enforce_rate_limit(db, request, "register_provider", payload.email)
    if payload.confirm_password is not None and payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )

    mobile_norm = normalize_mobile(payload.phone_number)
    if len(mobile_norm) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid 10-digit phone number.",
        )

    if db.users.find_one({"phone_number": mobile_norm}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this phone number already exists.",
        )

    # Validate requested service IDs exist
    service_oids = [to_object_id(sid, "service ID") for sid in set(payload.service_ids)]
    valid_services = list(db.services.find({"_id": {"$in": service_oids}, "is_active": True}))
    if not valid_services:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least one valid active service.",
        )

    email = normalize_email(payload.email)
    now = utc_now()
    user_doc = {
        "full_name": payload.owner_name,
        "email": email,
        "phone_number": mobile_norm,
        "password_hash": hash_password(payload.password),
        "role": "provider",  # Always enforced server-side
        "account_status": "active",
        "email_verified": False,
        "created_at": now,
        "updated_at": now,
        "last_login_at": now,
    }
    try:
        u_res = db.users.insert_one(user_doc)
        user_doc["_id"] = u_res.inserted_id
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    next_num = db.provider_profiles.count_documents({}) + 1
    provider_code = f"P{next_num}"
    while db.provider_profiles.find_one({"provider_code": provider_code}):
        next_num += 1
        provider_code = f"P{next_num}"

    default_quota_setting = db.platform_settings.find_one({"key": "default_monthly_quota"})
    default_quota = int(default_quota_setting["value"]) if default_quota_setting else settings.DEFAULT_MONTHLY_QUOTA

    prof_doc = {
        "user_id": user_doc["_id"],
        "provider_code": provider_code,
        "business_name": payload.business_name,
        "owner_name": payload.owner_name,
        "phone_number": mobile_norm,
        "city": payload.city,
        "business_info": payload.business_info,
        "is_active": False,  # Requires admin approval & active subscription
        "approval_status": "pending",
        "monthly_quota": default_quota,
        "created_at": now,
        "updated_at": now,
    }
    p_res = db.provider_profiles.insert_one(prof_doc)
    prof_doc["_id"] = p_res.inserted_id

    for svc in valid_services:
        db.provider_services.insert_one(
            {
                "provider_id": prof_doc["_id"],
                "service_id": svc["_id"],
                "is_mandatory": False,
                "is_active": True,
                "priority": 100 + next_num,
                "created_at": now,
                "updated_at": now,
            }
        )

    period = current_period_key(now)
    db.subscriptions.insert_one(
        {
            "provider_id": prof_doc["_id"],
            "period_key": period,
            "plan_name": f"Standard Monthly ({default_quota} Leads)",
            "amount": settings.SUBSCRIPTION_AMOUNT_INR,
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
    )
    db.provider_quotas.insert_one(
        {
            "provider_id": prof_doc["_id"],
            "period_key": period,
            "quota_limit": default_quota,
            "used_count": 0,
            "reset_count": 0,
            "subscription_id": None,
            "last_reset_event_id": None,
            "created_at": now,
            "updated_at": now,
        }
    )

    user_doc["_provider_profile"] = prof_doc
    access_token, raw_refresh, _ = create_user_session(db, user_doc, request)
    set_auth_cookies(response, access_token, raw_refresh)
    return {
        "message": "Provider account created. Your profile is pending admin approval and subscription activation.",
        "user": _build_user_response(db, user_doc),
        "redirect_to": "/provider/dashboard",
    }


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Database = Depends(get_db),
):
    raw_identifier = (payload.identifier or (str(payload.email) if payload.email else "")).strip()
    if not raw_identifier:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter your email address or phone number.",
        )

    is_email = "@" in raw_identifier
    if is_email:
        lookup_key = normalize_email(raw_identifier)
        enforce_rate_limit(db, request, "login", lookup_key)
        user = db.users.find_one({"email": lookup_key})
    else:
        phone_norm = normalize_mobile(raw_identifier)
        if len(phone_norm) < 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please enter a valid email address or 10-digit phone number.",
            )
        enforce_rate_limit(db, request, "login", phone_norm)
        user = db.users.find_one({"phone_number": phone_norm})
        if not user:
            # Also handle records stored with formatting/country code
            user = db.users.find_one({"phone_number": raw_identifier})

    if not user or not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/phone number or password.",
        )

    if user.get("account_status") == "suspended":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is suspended. Please contact an administrator.",
        )

    # Dynamically select role strictly from the stored MongoDB account record
    actual_role = user.get("role")

    now = utc_now()
    db.users.update_one({"_id": user["_id"]}, {"$set": {"last_login_at": now, "updated_at": now}})
    user["last_login_at"] = now

    access_token, raw_refresh, _ = create_user_session(db, user, request)
    set_auth_cookies(response, access_token, raw_refresh)

    redirect_map = {
        "customer": "/customer/dashboard",
        "provider": "/provider/dashboard",
        "admin": "/admin/dashboard",
    }
    return {
        "message": "Signed in successfully.",
        "role": actual_role,
        "user": _build_user_response(db, user),
        "redirect_to": redirect_map.get(actual_role, "/"),
    }


@router.post("/refresh")
def refresh_session(
    request: Request,
    response: Response,
    db: Database = Depends(get_db),
):
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if not raw_refresh:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token missing.")

    token_hash = hash_token(raw_refresh)
    session_doc = db.user_sessions.find_one({"refresh_token_hash": token_hash})
    if not session_doc:
        clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token.")

    now = utc_now()
    # Reuse detection: if already revoked, revoke entire family
    if session_doc.get("revoked_at") is not None:
        db.user_sessions.update_many(
            {"family_id": session_doc["family_id"], "revoked_at": None},
            {"$set": {"revoked_at": now}},
        )
        clear_auth_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected. Please sign in again.",
        )

    exp = session_doc.get("expires_at")
    if exp is not None:
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < now:
            clear_auth_cookies(response)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired.")

    user = db.users.find_one({"_id": session_doc["user_id"]}, {"password_hash": 0})
    if not user or user.get("account_status") == "suspended":
        clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account unavailable.")

    # Rotate refresh token atomically
    db.user_sessions.update_one(
        {"_id": session_doc["_id"]},
        {"$set": {"revoked_at": now, "last_used_at": now}},
    )
    access_token, new_refresh, _ = create_user_session(
        db, user, request, family_id=session_doc.get("family_id")
    )
    set_auth_cookies(response, access_token, new_refresh)
    return {
        "message": "Session refreshed.",
        "user": _build_user_response(db, user),
    }


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Database = Depends(get_db),
):
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if raw_refresh:
        db.user_sessions.update_one(
            {"refresh_token_hash": hash_token(raw_refresh)},
            {"$set": {"revoked_at": utc_now()}},
        )
    clear_auth_cookies(response)
    return {"message": "Signed out successfully."}


@router.get("/me")
def get_me(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    return {"user": _build_user_response(db, current_user)}


@router.patch("/me")
def update_me(
    payload: ProfileUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    now = utc_now()
    user_updates: dict[str, Any] = {"updated_at": now}
    if payload.full_name is not None:
        user_updates["full_name"] = payload.full_name.strip()
    if payload.phone_number is not None:
        mobile_norm = normalize_mobile(payload.phone_number)
        if len(mobile_norm) < 10:
            raise HTTPException(status_code=400, detail="Invalid phone number.")
        user_updates["phone_number"] = mobile_norm

    db.users.update_one({"_id": current_user["_id"]}, {"$set": user_updates})

    if current_user.get("role") == "provider" and current_user.get("_provider_id"):
        prof_updates: dict[str, Any] = {"updated_at": now}
        if payload.business_name is not None:
            prof_updates["business_name"] = payload.business_name.strip()
        if payload.city is not None:
            prof_updates["city"] = payload.city.strip()
        if payload.business_info is not None:
            prof_updates["business_info"] = payload.business_info.strip()
        if payload.full_name is not None:
            prof_updates["owner_name"] = payload.full_name.strip()
        if payload.phone_number is not None:
            prof_updates["phone_number"] = normalize_mobile(payload.phone_number)
        db.provider_profiles.update_one(
            {"_id": to_object_id(current_user["_provider_id"], "provider ID")},
            {"$set": prof_updates},
        )

    fresh_user = db.users.find_one({"_id": current_user["_id"]}, {"password_hash": 0})
    return {"message": "Profile updated.", "user": _build_user_response(db, fresh_user or current_user)}


@router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Database = Depends(get_db),
):
    email = normalize_email(payload.email)
    enforce_rate_limit(db, request, "forgot_password", email, max_attempts=8)

    user = db.users.find_one({"email": email}, {"_id": 1, "role": 1})
    reset_token_plain = None
    if user:
        raw = generate_opaque_token(32)
        now = utc_now()
        # Invalidate previous unused tokens for this user
        db.password_reset_tokens.update_many(
            {"user_id": user["_id"], "used_at": None},
            {"$set": {"used_at": now}},
        )
        db.password_reset_tokens.insert_one(
            {
                "user_id": user["_id"],
                "token_hash": hash_token(raw),
                "expires_at": now + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
                "used_at": None,
                "created_at": now,
            }
        )
        if not settings.is_production and settings.EXPOSE_RESET_TOKEN_IN_DEV:
            reset_token_plain = raw

    resp: dict[str, Any] = {
        "message": "If an account exists with that email, a password reset link has been generated.",
    }
    if reset_token_plain:
        resp["dev_reset_token"] = reset_token_plain
        resp["dev_reset_url"] = f"/reset-password?token={reset_token_plain}"
    return resp


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Database = Depends(get_db),
):
    enforce_rate_limit(db, request, "reset_password", "global", max_attempts=10)
    if payload.confirm_password is not None and payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")

    now = utc_now()
    token_doc = db.password_reset_tokens.find_one(
        {"token_hash": hash_token(payload.token), "used_at": None}
    )
    if not token_doc:
        raise HTTPException(status_code=400, detail="Invalid or already used password reset token.")

    exp = token_doc.get("expires_at")
    if exp is not None:
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < now:
            raise HTTPException(status_code=400, detail="Password reset token has expired.")

    db.users.update_one(
        {"_id": token_doc["user_id"]},
        {"$set": {"password_hash": hash_password(payload.new_password), "updated_at": now}},
    )
    db.password_reset_tokens.update_one({"_id": token_doc["_id"]}, {"$set": {"used_at": now}})
    # Revoke all existing sessions for security
    db.user_sessions.update_many(
        {"user_id": token_doc["user_id"], "revoked_at": None},
        {"$set": {"revoked_at": now}},
    )
    return {"message": "Password has been reset successfully. Please sign in with your new password."}
