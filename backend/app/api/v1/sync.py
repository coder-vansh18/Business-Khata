from typing import List, Literal
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import BusinessContext, get_business_context
from app.core.database import get_db
from app.models.accounting import SyncOperation
from app.schemas.transaction import (
    ExpenseCreate,
    PaymentCreate,
    SaleOrPurchaseCreate,
)
from app.services.accounting_service import (
    create_expense,
    create_payment,
    create_sale_or_purchase,
)

router = APIRouter(prefix="/sync", tags=["Offline Sync"])


class SyncOpIn(BaseModel):
    idempotency_key: str
    operation_type: Literal["sale", "purchase", "payment_received", "payment_made", "expense"]
    payload: dict


class SyncBatchIn(BaseModel):
    operations: List[SyncOpIn]


@router.post("/batch")
def sync_batch(
    batch: SyncBatchIn,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    results = []
    for op in batch.operations:
        existing_op = db.scalar(
            select(SyncOperation).where(
                SyncOperation.business_id == ctx.business_id,
                SyncOperation.idempotency_key == op.idempotency_key,
            )
        )
        if existing_op and existing_op.status == "synced":
            results.append(
                {
                    "idempotency_key": op.idempotency_key,
                    "status": "synced",
                    "resource_id": str(existing_op.resource_id) if existing_op.resource_id else None,
                    "duplicate": True,
                }
            )
            continue

        try:
            data = dict(op.payload)
            data["idempotency_key"] = op.idempotency_key
            if op.operation_type in ("sale", "purchase"):
                tx = create_sale_or_purchase(
                    db,
                    ctx.business_id,
                    ctx.user.id,
                    op.operation_type,
                    SaleOrPurchaseCreate(**data),
                    ctx.lang,
                )
            elif op.operation_type in ("payment_received", "payment_made"):
                tx = create_payment(
                    db,
                    ctx.business_id,
                    ctx.user.id,
                    op.operation_type,
                    PaymentCreate(**data),
                )
            else:
                tx = create_expense(
                    db,
                    ctx.business_id,
                    ctx.user.id,
                    ExpenseCreate(**data),
                )

            if not existing_op:
                db.add(
                    SyncOperation(
                        business_id=ctx.business_id,
                        user_id=ctx.user.id,
                        idempotency_key=op.idempotency_key,
                        operation_type=op.operation_type,
                        status="synced",
                        resource_id=tx.id,
                    )
                )
                db.commit()

            results.append(
                {
                    "idempotency_key": op.idempotency_key,
                    "status": "synced",
                    "resource_id": str(tx.id),
                    "transaction_number": tx.transaction_number,
                }
            )
        except Exception as exc:
            db.rollback()
            results.append(
                {
                    "idempotency_key": op.idempotency_key,
                    "status": "failed",
                    "error": str(exc),
                }
            )
    return {"results": results}
