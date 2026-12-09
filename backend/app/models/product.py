import uuid
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, MoneyType, TimestampMixin


class Product(Base, TimestampMixin):
    __tablename__ = "products"
    __table_args__ = (
        Index("ix_products_business_name", "business_id", "name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    specification: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)  # e.g. 2.00 mm, Gold Plated
    unit: Mapped[str] = mapped_column(String(40), default="Pieces", nullable=False)
    default_purchase_rate: Mapped[Optional[Decimal]] = mapped_column(MoneyType, nullable=True)
    default_selling_rate: Mapped[Optional[Decimal]] = mapped_column(MoneyType, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
