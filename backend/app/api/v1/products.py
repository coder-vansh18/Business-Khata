from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import BusinessContext, get_business_context
from app.core.database import get_db
from app.core.i18n import t
from app.models.product import Product
from app.schemas.product import ProductCreate, ProductOut, ProductUpdate

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=List[ProductOut])
def list_products(
    search: Optional[str] = Query(default=None),
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Product)
        .where(Product.business_id == ctx.business_id, Product.is_active.is_(True))
        .order_by(Product.name.asc())
    )
    if search:
        stmt = stmt.where(Product.name.ilike(f"%{search.strip()}%"))
    return [ProductOut.model_validate(p) for p in db.scalars(stmt).all()]


@router.post("", response_model=ProductOut)
def create_product(
    payload: ProductCreate,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    prod = Product(
        business_id=ctx.business_id,
        name=payload.name.strip(),
        category=payload.category,
        specification=payload.specification,
        unit=payload.unit.strip(),
        default_purchase_rate=payload.default_purchase_rate,
        default_selling_rate=payload.default_selling_rate,
        description=payload.description,
    )
    db.add(prod)
    db.commit()
    db.refresh(prod)
    return ProductOut.model_validate(prod)


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: uuid.UUID,
    payload: ProductUpdate,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    prod = db.scalar(
        select(Product).where(Product.id == product_id, Product.business_id == ctx.business_id)
    )
    if not prod:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", ctx.lang))
    for field in (
        "name",
        "category",
        "specification",
        "unit",
        "default_purchase_rate",
        "default_selling_rate",
        "description",
        "is_active",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(prod, field, val)
    db.commit()
    db.refresh(prod)
    return ProductOut.model_validate(prod)
