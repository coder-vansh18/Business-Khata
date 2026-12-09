from datetime import date
from decimal import Decimal
import json
from typing import List
from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import BusinessContext, get_business_context, get_current_user
from app.core.database import get_db
from app.models.accounting import AuditLog
from app.models.base import ZERO_MONEY
from app.models.business import Business, BusinessMembership, User
from app.models.contact import Contact
from app.models.payment import CashAccount, CashAccountEntry
from app.models.product import Product
from app.models.transaction import Transaction
from app.schemas.auth import BusinessCreate, BusinessOut, BusinessUpdate
from app.schemas.reports import OpeningBalanceUpdate
from app.services.accounting_service import q_money
from app.services.auth_service import create_additional_business

router = APIRouter(prefix="/businesses", tags=["Businesses"])


@router.get("", response_model=List[BusinessOut])
def list_my_businesses(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    businesses = db.scalars(
        select(Business)
        .join(BusinessMembership)
        .where(BusinessMembership.user_id == current_user.id, BusinessMembership.is_active.is_(True))
    ).all()
    return [BusinessOut.model_validate(b) for b in businesses]


@router.post("", response_model=BusinessOut)
def create_business(
    payload: BusinessCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    biz = create_additional_business(db, current_user, payload)
    return BusinessOut.model_validate(biz)


@router.get("/current", response_model=BusinessOut)
def get_current_business(ctx: BusinessContext = Depends(get_business_context)):
    return BusinessOut.model_validate(ctx.business)


@router.patch("/current", response_model=BusinessOut)
def update_current_business(
    payload: BusinessUpdate,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    biz = ctx.business
    for field in ("name", "business_type", "phone", "address", "city", "state", "gstin", "costing_method"):
        val = getattr(payload, field)
        if val is not None:
            setattr(biz, field, val)
    db.commit()
    db.refresh(biz)
    return BusinessOut.model_validate(biz)


@router.put("/current/opening-balances")
def update_opening_balances(
    payload: OpeningBalanceUpdate,
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    for acc_type, new_op in [("cash", payload.opening_cash), ("bank", payload.opening_bank)]:
        if new_op is None:
            continue
        acc = db.scalar(
            select(CashAccount).where(
                CashAccount.business_id == ctx.business_id,
                CashAccount.account_type == acc_type,
            )
        )
        if not acc:
            acc = CashAccount(
                business_id=ctx.business_id,
                account_type=acc_type,
                name="Cash in Hand" if acc_type == "cash" else "Bank / UPI",
                opening_balance=new_op,
                current_balance=new_op,
            )
            db.add(acc)
        else:
            diff = q_money(new_op - Decimal(acc.opening_balance))
            acc.opening_balance = q_money(new_op)
            acc.current_balance = q_money(Decimal(acc.current_balance) + diff)

    db.add(
        AuditLog(
            business_id=ctx.business_id,
            user_id=ctx.user.id,
            action="update",
            entity_type="opening_balances",
            entity_id=ctx.business_id,
            summary="Updated opening cash/bank balances",
        )
    )
    db.commit()
    return {"status": "ok"}


@router.get("/current/backup")
def export_business_backup(
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    contacts = db.scalars(select(Contact).where(Contact.business_id == ctx.business_id)).all()
    products = db.scalars(select(Product).where(Product.business_id == ctx.business_id)).all()
    txs = db.scalars(select(Transaction).where(Transaction.business_id == ctx.business_id)).all()
    cash_accounts = db.scalars(select(CashAccount).where(CashAccount.business_id == ctx.business_id)).all()

    backup = {
        "exported_at": date.today().isoformat(),
        "business": {"id": str(ctx.business.id), "name": ctx.business.name},
        "cash_accounts": [
            {
                "account_type": a.account_type,
                "opening_balance": str(a.opening_balance),
                "current_balance": str(a.current_balance),
            }
            for a in cash_accounts
        ],
        "contacts": [
            {
                "id": str(c.id),
                "name": c.name,
                "phone": c.phone,
                "opening_receivable": str(c.opening_receivable),
                "opening_payable": str(c.opening_payable),
            }
            for c in contacts
        ],
        "products": [
            {"id": str(p.id), "name": p.name, "unit": p.unit, "specification": p.specification}
            for p in products
        ],
        "transactions": [
            {
                "id": str(t.id),
                "number": t.transaction_number,
                "type": t.transaction_type,
                "date": t.transaction_date.isoformat(),
                "status": t.status,
                "total_amount": str(t.total_amount),
                "paid_amount": str(t.paid_amount),
            }
            for t in txs
        ],
    }
    return Response(
        content=json.dumps(backup, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="khata-backup-{date.today().isoformat()}.json"'},
    )
