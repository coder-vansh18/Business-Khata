import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class TransactionItemIn(BaseModel):
    product_id: Optional[uuid.UUID] = None
    item_name: str = Field(..., min_length=1, max_length=200)
    specification: Optional[str] = None
    unit: str = Field(default="Pieces", min_length=1, max_length=40)
    quantity: Decimal = Field(..., gt=Decimal("0"))
    rate: Decimal = Field(..., ge=Decimal("0"))


class TransactionItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: Optional[uuid.UUID]
    item_name: str
    specification: Optional[str]
    unit: str
    quantity: Decimal
    returned_quantity: Decimal
    rate: Decimal
    line_total: Decimal
    allocated_cost: Decimal
    has_incomplete_cost: bool


class SaleOrPurchaseCreate(BaseModel):
    transaction_date: date
    contact_id: Optional[uuid.UUID] = None
    items: List[TransactionItemIn] = Field(..., min_length=1)
    paid_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    payment_method: Optional[Literal["cash", "bank_transfer", "upi", "other", "credit"]] = "credit"
    reference_number: Optional[str] = None
    notes: Optional[str] = None
    status: Literal["draft", "posted"] = "posted"
    idempotency_key: Optional[str] = None


class PaymentCreate(BaseModel):
    payment_date: date
    contact_id: uuid.UUID
    amount: Decimal = Field(..., gt=Decimal("0"))
    payment_method: Literal["cash", "bank_transfer", "upi", "other"] = "cash"
    linked_invoice_id: Optional[uuid.UUID] = None
    reference_number: Optional[str] = None
    notes: Optional[str] = None
    idempotency_key: Optional[str] = None


class ExpenseCreate(BaseModel):
    expense_date: date
    category: str = Field(..., min_length=1, max_length=100)
    amount: Decimal = Field(..., gt=Decimal("0"))
    payment_method: Literal["cash", "bank_transfer", "upi", "other"] = "cash"
    reference_number: Optional[str] = None
    notes: Optional[str] = None
    idempotency_key: Optional[str] = None


class ReturnItemIn(BaseModel):
    original_transaction_item_id: uuid.UUID
    returned_quantity: Decimal = Field(..., gt=Decimal("0"))


class ReturnCreate(BaseModel):
    return_date: date
    original_transaction_id: uuid.UUID
    items: List[ReturnItemIn] = Field(..., min_length=1)
    settlement_type: Literal["adjust_balance", "cash_refund", "bank_refund"] = "adjust_balance"
    reason: Optional[str] = None
    idempotency_key: Optional[str] = None


class ReversalRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    transaction_number: str
    transaction_type: str
    status: str
    transaction_date: date
    contact_id: Optional[uuid.UUID]
    contact_name: Optional[str] = None
    total_amount: Decimal
    paid_amount: Decimal
    outstanding_amount: Decimal
    payment_method: Optional[str]
    reference_number: Optional[str]
    notes: Optional[str]
    total_cogs: Decimal
    gross_profit: Decimal
    has_incomplete_cost: bool
    cost_status: str = "complete"
    reversed_transaction_id: Optional[uuid.UUID]
    reversal_reason: Optional[str]
    posted_at: Optional[datetime]
    created_at: datetime
    items: List[TransactionItemOut] = []
