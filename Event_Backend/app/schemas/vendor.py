from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.roles import UserRole


VendorApprovalStatus = Literal["approved", "rejected", "suspended"]
VendorListingStatus = Literal["approved", "rejected"]
VendorBookingStatus = Literal["accepted", "declined", "completed"]


class VendorRegister(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    business_name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    phone: str = Field(min_length=7, max_length=30)


class VendorProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    business_name: str
    description: str | None
    phone: str
    status: str
    rejection_reason: str | None
    created_at: datetime
    full_name: str
    email: EmailStr
    role: UserRole
    commission_percent: Decimal

class VendorStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: VendorApprovalStatus
    rejection_reason: str | None = Field(default=None, max_length=1000)


class VendorListingReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: VendorListingStatus
    rejection_reason: str | None = Field(default=None, max_length=1000)


class VendorBookingStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: VendorBookingStatus


class CommissionStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["settled"]


class CommissionRatesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_rate: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)
    vendor_rate: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)


class CommissionRatesRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_rate: Decimal
    vendor_rate: Decimal
    updated_at: datetime
