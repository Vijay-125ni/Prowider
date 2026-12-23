from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


class CreateEnquiryRequest(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    mobile_number: str = Field(min_length=10, max_length=20)
    city: str = Field(min_length=2, max_length=80)
    service_id: str = Field(min_length=1)
    description: str = Field(min_length=5, max_length=2000)

    @field_validator("customer_name", "mobile_number", "city", "description")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()


class AdminCreateServiceRequest(BaseModel):
    code: Optional[str] = Field(default=None, max_length=60)
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=600)
    icon: str = Field(default="wrench", max_length=40)
    required_providers: int = Field(default=3, ge=1, le=10)
    is_active: bool = True


class AdminUpdateServiceRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=600)
    icon: Optional[str] = Field(default=None, max_length=40)
    required_providers: Optional[int] = Field(default=None, ge=1, le=10)
    is_active: Optional[bool] = None


class ProviderServiceMappingInput(BaseModel):
    service_id: str
    is_mandatory: bool = False
    is_active: bool = True
    priority: int = Field(default=100, ge=1, le=999)


class AdminCreateProviderRequest(BaseModel):
    provider_code: Optional[str] = Field(default=None, max_length=20)
    business_name: str = Field(min_length=2, max_length=140)
    owner_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone_number: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    city: str = Field(default="Bengaluru", min_length=2, max_length=80)
    business_info: str = Field(default="", max_length=1000)
    is_active: bool = True
    approval_status: Literal["approved", "pending", "rejected"] = "approved"
    monthly_quota: int = Field(default=10, ge=0, le=500)
    services: list[ProviderServiceMappingInput] = Field(default_factory=list)


class AdminUpdateProviderRequest(BaseModel):
    business_name: Optional[str] = Field(default=None, min_length=2, max_length=140)
    owner_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone_number: Optional[str] = Field(default=None, min_length=10, max_length=20)
    city: Optional[str] = Field(default=None, min_length=2, max_length=80)
    business_info: Optional[str] = Field(default=None, max_length=1000)
    is_active: Optional[bool] = None
    approval_status: Optional[Literal["approved", "pending", "rejected"]] = None
    monthly_quota: Optional[int] = Field(default=None, ge=0, le=500)
    reset_current_quota_used: Optional[bool] = False
    services: Optional[list[ProviderServiceMappingInput]] = None


class SubscribeRequest(BaseModel):
    provider_id: Optional[str] = None
    plan_name: str = Field(default="Standard Monthly (10 Leads)", max_length=80)
    period_key: Optional[str] = None


class UpdateSettingsRequest(BaseModel):
    simulate_notification_failure: Optional[bool] = None
    default_monthly_quota: Optional[int] = Field(default=None, ge=1, le=500)
    subscription_amount_inr: Optional[int] = Field(default=None, ge=100, le=500000)


class TestGenerateEnquiryRequest(BaseModel):
    service_id: str
    count: int = Field(default=1, ge=1, le=20)
    city: str = Field(default="Bengaluru", max_length=80)
    include_duplicates: bool = False
    prefix: str = Field(default="Custom Test", max_length=40)
    custom_mobile: Optional[str] = Field(default=None, max_length=20)


class TestSimulateWebhookRequest(BaseModel):
    provider_id: Optional[str] = None
    payment_ref: Optional[str] = None
    event_id: Optional[str] = None
    action: Literal["success", "failed", "duplicate_last", "invalid_signature"] = "success"
