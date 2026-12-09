import uuid
from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, Date, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, MoneyType, QtyType, TimestampMixin, ZERO_MONEY, ZERO_QTY


class PurchaseLot(Base, TimestampMixin):
    __tablename__ = "purchase_lots"
    __table_args__ = (
        Index("ix_purchase_lots_fifo", "business_id", "product_id", "unit", "purchase_date", "created_at"),
        Index("ix_purchase_lots_name_fifo", "business_id", "item_name_normalized", "unit", "purchase_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transaction_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("transaction_items.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    product_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid, ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    item_name_normalized: Mapped[str] = mapped_column(String(220), nullable=False)
    specification_normalized: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    unit: Mapped[str] = mapped_column(String(40), nullable=False)
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    initial_quantity: Mapped[Decimal] = mapped_column(QtyType, default=ZERO_QTY, nullable=False)
    remaining_quantity: Mapped[Decimal] = mapped_column(QtyType, default=ZERO_QTY, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CostAllocation(Base, TimestampMixin):
    __tablename__ = "cost_allocations"
    __table_args__ = (
        Index("ix_cost_allocations_sale_item", "sale_transaction_item_id"),
        Index("ix_cost_allocations_lot", "purchase_lot_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sale_transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sale_transaction_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("transaction_items.id", ondelete="CASCADE"), nullable=False
    )
    purchase_lot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("purchase_lots.id", ondelete="RESTRICT"), nullable=False
    )
    allocated_quantity: Mapped[Decimal] = mapped_column(QtyType, default=ZERO_QTY, nullable=False)
    reversed_quantity: Mapped[Decimal] = mapped_column(QtyType, default=ZERO_QTY, nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(MoneyType, default=ZERO_MONEY, nullable=False)
    is_reversed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    purchase_lot = relationship("PurchaseLot")
