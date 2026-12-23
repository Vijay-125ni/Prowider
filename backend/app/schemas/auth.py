from typing import Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


RoleLiteral = Literal["customer", "provider", "admin"]


class CustomerRegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone_number: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @field_validator("full_name", "phone_number")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()


class ProviderRegisterRequest(BaseModel):
    business_name: str = Field(min_length=2, max_length=140)
    owner_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone_number: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: Optional[str] = Field(default=None, max_length=128)
    city: str = Field(min_length=2, max_length=80)
    service_ids: list[str] = Field(min_length=1)
    business_info: str = Field(default="", max_length=1000)

    @field_validator("business_name", "owner_name", "phone_number", "city", "business_info")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()


class LoginRequest(BaseModel):
    identifier: Optional[str] = Field(default=None, min_length=3, max_length=160)
    email: Optional[EmailStr] = None
    password: str = Field(min_length=1, max_length=128)
    expected_role: Optional[RoleLiteral] = None

    @field_validator("identifier")
    @classmethod
    def strip_identifier(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v is not None else v


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: Optional[str] = Field(default=None, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone_number: Optional[str] = Field(default=None, min_length=10, max_length=20)
    # Provider optional updates
    business_name: Optional[str] = Field(default=None, min_length=2, max_length=140)
    city: Optional[str] = Field(default=None, min_length=2, max_length=80)
    business_info: Optional[str] = Field(default=None, max_length=1000)


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    email: str
    phone_number: str
    role: RoleLiteral
    account_status: str
    email_verified: bool
    provider_profile: Optional[dict[str, Any]] = None
    created_at: Optional[str] = None
    last_login_at: Optional[str] = None
