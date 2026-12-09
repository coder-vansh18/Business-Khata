import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class ContactCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    notes: Optional[str] = None
    roles: List[Literal["customer", "supplier"]] = Field(..., min_length=1)
    opening_receivable: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    opening_payable: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    opening_date: Optional[date] = None


class ContactUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    notes: Optional[str] = None
    roles: Optional[List[Literal["customer", "supplier"]]] = None
    opening_receivable: Optional[Decimal] = Field(None, ge=Decimal("0"))
    opening_payable: Optional[Decimal] = Field(None, ge=Decimal("0"))


class ContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    name: str
    phone: Optional[str]
    address: Optional[str]
    city: Optional[str]
    state: Optional[str]
    notes: Optional[str]
    roles: List[str]
    opening_receivable: Decimal
    opening_payable: Decimal
    current_receivable: Decimal = Decimal("0.00")
    current_payable: Decimal = Decimal("0.00")
    net_balance: Decimal = Decimal("0.00")  # positive = receivable from contact, negative = payable to contact
    created_at: datetime


class LedgerEntryOut(BaseModel):
    date: date
    transaction_id: Optional[uuid.UUID] = None
    transaction_number: Optional[str] = None
    transaction_type: str
    description: str
    debit: Decimal = Decimal("0.00")
    credit: Decimal = Decimal("0.00")
    running_balance: Decimal = Decimal("0.00")
    payment_method: Optional[str] = None
    notes: Optional[str] = None


class ContactLedgerOut(BaseModel):
    contact: ContactOut
    opening_balance: Decimal
    total_debit: Decimal
    total_credit: Decimal
    closing_balance: Decimal
    entries: List[LedgerEntryOut]
