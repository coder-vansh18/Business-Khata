import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class BusinessCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    business_type: Optional[str] = "Artificial Jewellery, Semi-Precious Stones & Beads"
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    gstin: Optional[str] = None
    opening_cash: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    opening_bank: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    opening_date: Optional[date] = None


class BusinessUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=200)
    business_type: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    gstin: Optional[str] = None
    costing_method: Optional[str] = None


class BusinessOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    business_type: str
    phone: Optional[str]
    address: Optional[str]
    city: Optional[str]
    state: Optional[str]
    gstin: Optional[str]
    currency: str
    timezone: str
    costing_method: str
    is_active: bool
    created_at: datetime


class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=150)
    phone: Optional[str] = None
    password: str = Field(..., min_length=6, max_length=128)
    preferred_language: str = Field(default="en", pattern="^(en|hi)$")
    business_name: str = Field(..., min_length=2, max_length=200)
    opening_cash: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    opening_bank: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserPreferencesUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=150)
    phone: Optional[str] = None
    preferred_language: Optional[str] = Field(None, pattern="^(en|hi)$")
    preferred_theme: Optional[str] = Field(None, pattern="^(light|dark)$")


class MembershipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    role: str
    is_default: bool
    business: BusinessOut


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    phone: Optional[str]
    preferred_language: str
    preferred_theme: str
    is_active: bool
    memberships: List[MembershipOut] = []


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
    active_business_id: uuid.UUID
