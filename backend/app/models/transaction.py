import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, MoneyType, QtyType, TimestampMixin, ZERO_MONEY, ZERO_QTY


class Transaction(Base, TimestampMixin):
    __tablename__ = "transactions"
    __table_args__ = (
        UniqueConstraint("business_id", "idempotency_key", name="uq_transactions_business_idempotency"),
        Index("ix_transactions_business_date", "business_id", "transaction_date"),
        Index("ix_transactions_business_type", "business_id", "transaction_type"),
        Index("ix_transactions_business_contact", "business_id", "contact_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transaction_number: Mapped[str] = mapped_column(String(40), nullable=False)
    # sale, purchase, payment_received, payment_made, sales_return, purchase_return, expense, reversal
    transaction_type: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="posted", nullable=False)  # draft, posted, reversed
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    contact_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("contacts.id", ondelete="RESTRICT"), nullable=True
    )
    total_amount: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    outstanding_amount: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    payment_method: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)  # cash, bank_transfer, upi, other, credit
    reference_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Costing summary for sales
    total_cogs: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    gross_profit: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    has_incomplete_cost: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cost_status: Mapped[str] = mapped_column(String(20), default="complete", server_default="complete", nullable=False)  # complete, incomplete, reconciled

    # Reversal / Audit links
    reversed_transaction_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("transactions.id", ondelete="SET NULL"), nullable=True
    )
    reversal_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    posted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    items = relationship("TransactionItem", back_populates="transaction", cascade="all, delete-orphan")
    contact = relationship("Contact")


class TransactionItem(Base, TimestampMixin):
    __tablename__ = "transaction_items"
    __table_args__ = (
        Index("ix_transaction_items_tx", "transaction_id"),
        Index("ix_transaction_items_product", "business_id", "product_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    item_name: Mapped[str] = mapped_column(String(200), nullable=False)
    specification: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    unit: Mapped[str] = mapped_column(String(40), default="Pieces", nullable=False)
    quantity: Mapped[Decimal] = mapped_column(QtyType, default=ZERO_QTY, nullable=False)
    returned_quantity: Mapped[Decimal] = mapped_column(QtyType, default=ZERO_QTY, nullable=False)
    rate: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    line_total: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    allocated_cost: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    has_incomplete_cost: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    transaction = relationship("Transaction", back_populates="items")
    product = relationship("Product")
