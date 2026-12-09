import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    category: Optional[str] = None
    specification: Optional[str] = None
    unit: str = Field(default="Pieces", min_length=1, max_length=40)
    default_purchase_rate: Optional[Decimal] = Field(None, ge=Decimal("0"))
    default_selling_rate: Optional[Decimal] = Field(None, ge=Decimal("0"))
    description: Optional[str] = None


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    category: Optional[str] = None
    specification: Optional[str] = None
    unit: Optional[str] = Field(None, min_length=1, max_length=40)
    default_purchase_rate: Optional[Decimal] = Field(None, ge=Decimal("0"))
    default_selling_rate: Optional[Decimal] = Field(None, ge=Decimal("0"))
    description: Optional[str] = None
    is_active: Optional[bool] = None


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    name: str
    category: Optional[str]
    specification: Optional[str]
    unit: str
    default_purchase_rate: Optional[Decimal]
    default_selling_rate: Optional[Decimal]
    description: Optional[str]
    is_active: bool
    created_at: datetime
