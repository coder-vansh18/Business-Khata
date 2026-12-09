from datetime import date
from decimal import Decimal
from typing import List, Optional
import uuid
from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.i18n import t
from app.models.accounting import AuditLog, OpeningBalance
from app.models.base import ZERO_MONEY
from app.models.contact import Contact, ContactRole
from app.models.returns import Return
from app.models.transaction import Transaction
from app.schemas.contact import (
    ContactCreate,
    ContactLedgerOut,
    ContactOut,
    ContactUpdate,
    LedgerEntryOut,
)


def compute_contact_balances(db: Session, business_id: uuid.UUID, contact: Contact) -> tuple[Decimal, Decimal, Decimal]:
    """
    Returns (current_receivable, current_payable, net_balance).
    net_balance > 0 means customer owes business (receivable).
    net_balance < 0 means business owes supplier (payable).
    """
    net = Decimal(contact.opening_receivable) - Decimal(contact.opening_payable)

    txs = db.scalars(
        select(Transaction).where(
            Transaction.business_id == business_id,
            Transaction.contact_id == contact.id,
            Transaction.status == "posted",
        )
    ).all()

    return_map = {}
    return_tx_ids = [tx.id for tx in txs if tx.transaction_type in ("sales_return", "purchase_return")]
    if return_tx_ids:
        rets = db.scalars(select(Return).where(Return.transaction_id.in_(return_tx_ids))).all()
        return_map = {r.transaction_id: r for r in rets}

    for tx in txs:
        total = Decimal(tx.total_amount)
        paid = Decimal(tx.paid_amount)
        if tx.transaction_type == "sale":
            net += total - paid
        elif tx.transaction_type == "payment_received":
            net -= total
        elif tx.transaction_type == "sales_return":
            ret = return_map.get(tx.id)
            if not ret or ret.settlement_type == "adjust_balance":
                net -= total
        elif tx.transaction_type == "purchase":
            net -= total - paid
        elif tx.transaction_type == "payment_made":
            net += total
        elif tx.transaction_type == "purchase_return":
            ret = return_map.get(tx.id)
            if not ret or ret.settlement_type == "adjust_balance":
                net += total

    current_receivable = net if net > ZERO_MONEY else ZERO_MONEY
    current_payable = -net if net < ZERO_MONEY else ZERO_MONEY
    return current_receivable, current_payable, net


def to_contact_out(db: Session, business_id: uuid.UUID, contact: Contact) -> ContactOut:
    receivable, payable, net = compute_contact_balances(db, business_id, contact)
    return ContactOut(
        id=contact.id,
        business_id=contact.business_id,
        name=contact.name,
        phone=contact.phone,
        address=contact.address,
        city=contact.city,
        state=contact.state,
        notes=contact.notes,
        roles=[r.role_type for r in contact.roles],
        opening_receivable=Decimal(contact.opening_receivable),
        opening_payable=Decimal(contact.opening_payable),
        current_receivable=receivable,
        current_payable=payable,
        net_balance=net,
        created_at=contact.created_at,
    )


def create_contact(
    db: Session, business_id: uuid.UUID, user_id: uuid.UUID, payload: ContactCreate
) -> ContactOut:
    contact = Contact(
        business_id=business_id,
        name=payload.name.strip(),
        phone=payload.phone.strip() if payload.phone else None,
        address=payload.address,
        city=payload.city,
        state=payload.state,
        notes=payload.notes,
        opening_receivable=payload.opening_receivable,
        opening_payable=payload.opening_payable,
    )
    db.add(contact)
    db.flush()

    for role_type in set(payload.roles):
        db.add(ContactRole(business_id=business_id, contact_id=contact.id, role_type=role_type))

    as_of = payload.opening_date or date.today()
    if payload.opening_receivable > ZERO_MONEY:
        db.add(
            OpeningBalance(
                business_id=business_id,
                entity_type="customer_receivable",
                entity_id=contact.id,
                amount=payload.opening_receivable,
                as_of_date=as_of,
                notes=f"Opening receivable for {contact.name}",
            )
        )
    if payload.opening_payable > ZERO_MONEY:
        db.add(
            OpeningBalance(
                business_id=business_id,
                entity_type="supplier_payable",
                entity_id=contact.id,
                amount=payload.opening_payable,
                as_of_date=as_of,
                notes=f"Opening payable for {contact.name}",
            )
        )

    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action="create",
            entity_type="contact",
            entity_id=contact.id,
            summary=f"Created contact '{contact.name}' with roles {payload.roles}",
        )
    )
    db.commit()

    loaded = db.scalar(
        select(Contact).options(joinedload(Contact.roles)).where(Contact.id == contact.id)
    )
    return to_contact_out(db, business_id, loaded)


def list_contacts(
    db: Session,
    business_id: uuid.UUID,
    search: Optional[str] = None,
    role: Optional[str] = None,
) -> List[ContactOut]:
    stmt = (
        select(Contact)
        .options(joinedload(Contact.roles))
        .where(Contact.business_id == business_id, Contact.is_active.is_(True))
        .order_by(Contact.name.asc())
    )
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(Contact.name.ilike(pattern), Contact.phone.ilike(pattern)))
    if role in ("customer", "supplier"):
        stmt = stmt.join(ContactRole).where(ContactRole.role_type == role)

    contacts = db.scalars(stmt).unique().all()
    return [to_contact_out(db, business_id, c) for c in contacts]


def update_contact(
    db: Session,
    business_id: uuid.UUID,
    user_id: uuid.UUID,
    contact_id: uuid.UUID,
    payload: ContactUpdate,
    lang: str = "en",
) -> ContactOut:
    contact = db.scalar(
        select(Contact)
        .options(joinedload(Contact.roles))
        .where(Contact.id == contact_id, Contact.business_id == business_id)
    )
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", lang))

    if payload.name is not None:
        contact.name = payload.name.strip()
    if payload.phone is not None:
        contact.phone = payload.phone.strip() if payload.phone else None
    if payload.address is not None:
        contact.address = payload.address
    if payload.city is not None:
        contact.city = payload.city
    if payload.state is not None:
        contact.state = payload.state
    if payload.notes is not None:
        contact.notes = payload.notes
    if payload.opening_receivable is not None:
        contact.opening_receivable = payload.opening_receivable
    if payload.opening_payable is not None:
        contact.opening_payable = payload.opening_payable

    if payload.roles is not None:
        for existing_role in list(contact.roles):
            db.delete(existing_role)
        db.flush()
        for role_type in set(payload.roles):
            db.add(ContactRole(business_id=business_id, contact_id=contact.id, role_type=role_type))

    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action="update",
            entity_type="contact",
            entity_id=contact.id,
            summary=f"Updated contact '{contact.name}'",
        )
    )
    db.commit()
    db.refresh(contact)
    loaded = db.scalar(
        select(Contact).options(joinedload(Contact.roles)).where(Contact.id == contact.id)
    )
    return to_contact_out(db, business_id, loaded)


def get_contact_ledger(
    db: Session,
    business_id: uuid.UUID,
    contact_id: uuid.UUID,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    lang: str = "en",
) -> ContactLedgerOut:
    contact = db.scalar(
        select(Contact)
        .options(joinedload(Contact.roles))
        .where(Contact.id == contact_id, Contact.business_id == business_id)
    )
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", lang))

    txs = db.scalars(
        select(Transaction)
        .where(
            Transaction.business_id == business_id,
            Transaction.contact_id == contact.id,
            Transaction.status == "posted",
        )
        .order_by(Transaction.transaction_date.asc(), Transaction.created_at.asc())
    ).all()

    return_tx_ids = [tx.id for tx in txs if tx.transaction_type in ("sales_return", "purchase_return")]
    return_map = {}
    if return_tx_ids:
        rets = db.scalars(select(Return).where(Return.transaction_id.in_(return_tx_ids))).all()
        return_map = {r.transaction_id: r for r in rets}

    running = Decimal(contact.opening_receivable) - Decimal(contact.opening_payable)
    opening_for_period = running
    entries: List[LedgerEntryOut] = []
    total_debit = ZERO_MONEY
    total_credit = ZERO_MONEY

    for tx in txs:
        total = Decimal(tx.total_amount)
        paid = Decimal(tx.paid_amount)
        tx_entries: List[tuple[str, Decimal, Decimal, str]] = []

        if tx.transaction_type == "sale":
            tx_entries.append((f"Sale ({tx.transaction_number})", total, ZERO_MONEY, "sale"))
            if paid > ZERO_MONEY:
                tx_entries.append((f"Payment on Sale ({tx.transaction_number})", ZERO_MONEY, paid, "payment_received"))
        elif tx.transaction_type == "payment_received":
            tx_entries.append((f"Payment Received ({tx.transaction_number})", ZERO_MONEY, total, "payment_received"))
        elif tx.transaction_type == "sales_return":
            ret = return_map.get(tx.id)
            tx_entries.append((f"Sales Return ({tx.transaction_number})", ZERO_MONEY, total, "sales_return"))
            if ret and ret.settlement_type in ("cash_refund", "bank_refund"):
                tx_entries.append((f"Refund Paid ({tx.transaction_number})", ret.refund_amount, ZERO_MONEY, "refund_out"))
        elif tx.transaction_type == "purchase":
            tx_entries.append((f"Purchase ({tx.transaction_number})", ZERO_MONEY, total, "purchase"))
            if paid > ZERO_MONEY:
                tx_entries.append((f"Payment on Purchase ({tx.transaction_number})", paid, ZERO_MONEY, "payment_made"))
        elif tx.transaction_type == "payment_made":
            tx_entries.append((f"Payment Made ({tx.transaction_number})", total, ZERO_MONEY, "payment_made"))
        elif tx.transaction_type == "purchase_return":
            ret = return_map.get(tx.id)
            tx_entries.append((f"Purchase Return ({tx.transaction_number})", total, ZERO_MONEY, "purchase_return"))
            if ret and ret.settlement_type in ("cash_refund", "bank_refund"):
                tx_entries.append((f"Refund Received ({tx.transaction_number})", ZERO_MONEY, ret.refund_amount, "refund_in"))

        for desc, debit, credit, entry_type in tx_entries:
            if start_date and tx.transaction_date < start_date:
                running = running + debit - credit
                opening_for_period = running
                continue
            if end_date and tx.transaction_date > end_date:
                continue

            running = running + debit - credit
            total_debit += debit
            total_credit += credit
            entries.append(
                LedgerEntryOut(
                    date=tx.transaction_date,
                    transaction_id=tx.id,
                    transaction_number=tx.transaction_number,
                    transaction_type=entry_type,
                    description=desc,
                    debit=debit,
                    credit=credit,
                    running_balance=running,
                    payment_method=tx.payment_method,
                    notes=tx.notes,
                )
            )

    return ContactLedgerOut(
        contact=to_contact_out(db, business_id, contact),
        opening_balance=opening_for_period,
        total_debit=total_debit,
        total_credit=total_credit,
        closing_balance=running,
        entries=entries,
    )
