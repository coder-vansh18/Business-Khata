from datetime import date
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import BusinessContext, get_business_context
from app.core.database import get_db
from app.core.i18n import t
from app.models.transaction import Transaction
from app.schemas.transaction import (
    ExpenseCreate,
    PaymentCreate,
    ReturnCreate,
    ReversalRequest,
    SaleOrPurchaseCreate,
    TransactionOut,
)
from app.services.accounting_service import (
    create_expense,
    create_payment,
    create_return,
    create_sale_or_purchase,
    post_draft_transaction,
    reconcile_sale_cost,
    reverse_transaction,
)

router = APIRouter(prefix="/transactions", tags=["Transactions"])


def _to_tx_out(tx: Transaction) -> TransactionOut:
    out = TransactionOut.model_validate(tx)
    out.contact_name = tx.contact.name if tx.contact else None
    return out


@router.get("", response_model=List[TransactionOut])
def list_transactions(
    transaction_type: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    contact_id: Optional[uuid.UUID] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    limit: int = Query(default=100, le=500),
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Transaction)
        .options(joinedload(Transaction.items), joinedload(Transaction.contact))
        .where(Transaction.business_id == ctx.business_id)
        .order_by(Transaction.transaction_date.desc(), Transaction.created_at.desc())
        .limit(limit)
    )
    if transaction_type:
        stmt = stmt.where(Transaction.transaction_type == transaction_type)
    if status_filter:
        stmt = stmt.where(Transaction.status == status_filter)
    if contact_id:
        stmt = stmt.where(Transaction.contact_id == contact_id)
    if start_date:
        stmt = stmt.where(Transaction.transaction_date >= start_date)
    if end_date:
        stmt = stmt.where(Transaction.transaction_date <= end_date)

    txs = db.scalars(stmt).unique().all()
    return [_to_tx_out(tx) for tx in txs]


@router.get("/{tx_id}", response_model=TransactionOut)
def get_transaction(
    tx_id: uuid.UUID,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    tx = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items), joinedload(Transaction.contact))
        .where(Transaction.id == tx_id, Transaction.business_id == ctx.business_id)
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", ctx.lang))
    return _to_tx_out(tx)


@router.post("/sales", response_model=TransactionOut)
def create_sale(
    payload: SaleOrPurchaseCreate,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    tx = create_sale_or_purchase(db, ctx.business_id, ctx.user.id, "sale", payload, ctx.lang)
    return _to_tx_out(tx)


@router.post("/purchases", response_model=TransactionOut)
def create_purchase(
    payload: SaleOrPurchaseCreate,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    tx = create_sale_or_purchase(db, ctx.business_id, ctx.user.id, "purchase", payload, ctx.lang)
    return _to_tx_out(tx)


@router.post("/payments/received", response_model=TransactionOut)
def receive_payment(
    payload: PaymentCreate,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    tx = create_payment(db, ctx.business_id, ctx.user.id, "payment_received", payload)
    return _to_tx_out(tx)


@router.post("/payments/made", response_model=TransactionOut)
def make_payment(
    payload: PaymentCreate,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    tx = create_payment(db, ctx.business_id, ctx.user.id, "payment_made", payload)
    return _to_tx_out(tx)


@router.post("/expenses", response_model=TransactionOut)
def add_expense(
    payload: ExpenseCreate,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    tx = create_expense(db, ctx.business_id, ctx.user.id, payload)
    return _to_tx_out(tx)


@router.post("/returns", response_model=TransactionOut)
def add_return(
    payload: ReturnCreate,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    tx = create_return(db, ctx.business_id, ctx.user.id, payload, ctx.lang)
    return _to_tx_out(tx)


@router.post("/{tx_id}/post", response_model=TransactionOut)
def post_draft(
    tx_id: uuid.UUID,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    tx = post_draft_transaction(db, ctx.business_id, ctx.user.id, tx_id, ctx.lang)
    return _to_tx_out(tx)


@router.post("/{tx_id}/reverse", response_model=TransactionOut)
def reverse_tx(
    tx_id: uuid.UUID,
    payload: ReversalRequest,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    tx = reverse_transaction(db, ctx.business_id, ctx.user.id, tx_id, payload.reason, ctx.lang)
    return _to_tx_out(tx)


@router.post("/{tx_id}/reconcile-cost", response_model=TransactionOut)
def reconcile_tx_cost(
    tx_id: uuid.UUID,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    tx = reconcile_sale_cost(db, ctx.business_id, ctx.user.id, tx_id, ctx.lang)
    return _to_tx_out(tx)


@router.delete("/{tx_id}")
def delete_tx_forbidden(ctx: BusinessContext = Depends(get_business_context)):
    raise HTTPException(
        status_code=status.HTTP_405_METHOD_NOT_ALLOWED,
        detail=t("cannot_delete_posted", ctx.lang),
    )
