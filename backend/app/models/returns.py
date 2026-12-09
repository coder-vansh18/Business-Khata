import uuid
from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy import Date, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, MoneyType, QtyType, TimestampMixin, ZERO_MONEY, ZERO_QTY


class Return(Base, TimestampMixin):
    __tablename__ = "returns"
    __table_args__ = (
        Index("ix_returns_business_date", "business_id", "return_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    original_transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("transactions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    contact_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("contacts.id", ondelete="RESTRICT"), nullable=True
    )
    return_type: Mapped[str] = mapped_column(String(30), nullable=False)  # sales_return, purchase_return
    return_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    refund_amount: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    settlement_type: Mapped[str] = mapped_column(String(30), default="adjust_balance", nullable=False)  # adjust_balance, cash_refund, bank_refund
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    items = relationship("ReturnItem", back_populates="return_record", cascade="all, delete-orphan")


class ReturnItem(Base, TimestampMixin):
    __tablename__ = "return_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    return_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("returns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_transaction_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("transaction_items.id", ondelete="RESTRICT"), nullable=False
    )
    returned_quantity: Mapped[Decimal] = mapped_column(QtyType, default=ZERO_QTY, nullable=False)
    unit_rate: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    line_total: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    reversed_cost: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)

    return_record = relationship("Return", back_populates="items")
