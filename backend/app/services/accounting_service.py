from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional
import uuid
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.i18n import t
from app.models.accounting import AuditLog
from app.models.base import ZERO_MONEY, ZERO_QTY
from app.models.costing import CostAllocation, PurchaseLot
from app.models.expense import Expense
from app.models.payment import CashAccount, CashAccountEntry, Payment
from app.models.returns import Return, ReturnItem
from app.models.transaction import Transaction, TransactionItem
from app.schemas.transaction import (
    ExpenseCreate,
    PaymentCreate,
    ReturnCreate,
    SaleOrPurchaseCreate,
)


def q_money(val: Decimal) -> Decimal:
    return Decimal(val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def q_qty(val: Decimal) -> Decimal:
    return Decimal(val).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def normalize_name(name: str) -> str:
    return " ".join(name.strip().lower().split())


def _next_tx_number(db: Session, business_id: uuid.UUID, prefix: str) -> str:
    count = db.scalar(
        select(func.count(Transaction.id)).where(Transaction.business_id == business_id)
    ) or 0
    return f"{prefix}-{count + 1:05d}"


def _get_cash_account(db: Session, business_id: uuid.UUID, payment_method: str) -> CashAccount:
    acc_type = "cash" if payment_method == "cash" else "bank"
    acc = db.scalar(
        select(CashAccount).where(
            CashAccount.business_id == business_id,
            CashAccount.account_type == acc_type,
        )
    )
    if not acc:
        acc = CashAccount(
            business_id=business_id,
            account_type=acc_type,
            name="Cash in Hand" if acc_type == "cash" else "Bank / UPI",
            opening_balance=ZERO_MONEY,
            current_balance=ZERO_MONEY,
        )
        db.add(acc)
        db.flush()
    return acc


def _apply_cash_movement(
    db: Session,
    business_id: uuid.UUID,
    tx_id: uuid.UUID,
    payment_id: Optional[uuid.UUID],
    entry_date,
    direction: str,
    amount: Decimal,
    payment_method: str,
    description: str,
    lang: str = "en",
) -> None:
    if amount <= ZERO_MONEY:
        return
    acc = _get_cash_account(db, business_id, payment_method)
    if direction == "in":
        acc.current_balance = q_money(Decimal(acc.current_balance) + amount)
    else:
        if acc.account_type == "cash" and Decimal(acc.current_balance) < amount:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{t('insufficient_cash', lang)} (Available: ₹{acc.current_balance}, Required: ₹{amount})",
            )
        acc.current_balance = q_money(Decimal(acc.current_balance) - amount)

    db.add(
        CashAccountEntry(
            business_id=business_id,
            cash_account_id=acc.id,
            transaction_id=tx_id,
            payment_id=payment_id,
            entry_date=entry_date,
            direction=direction,
            amount=amount,
            payment_method=payment_method,
            description=description,
        )
    )


def _allocate_fifo_for_sale_item(
    db: Session,
    business_id: uuid.UUID,
    sale_tx_id: uuid.UUID,
    sale_item: TransactionItem,
    quantity_override: Optional[Decimal] = None,
) -> tuple[Decimal, bool]:
    stmt = select(PurchaseLot).where(
        PurchaseLot.business_id == business_id,
        PurchaseLot.is_active.is_(True),
        PurchaseLot.remaining_quantity > ZERO_QTY,
        func.lower(PurchaseLot.unit) == sale_item.unit.strip().lower(),
    )
    if sale_item.product_id:
        stmt = stmt.where(PurchaseLot.product_id == sale_item.product_id)
    else:
        stmt = stmt.where(PurchaseLot.item_name_normalized == normalize_name(sale_item.item_name))

    stmt = stmt.order_by(PurchaseLot.purchase_date.asc(), PurchaseLot.created_at.asc())
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    lots = db.scalars(stmt).all()
    needed = q_qty(quantity_override if quantity_override is not None else Decimal(sale_item.quantity))
    total_cost = ZERO_MONEY

    for lot in lots:
        if needed <= ZERO_QTY:
            break
        avail = q_qty(Decimal(lot.remaining_quantity))
        if avail <= ZERO_QTY:
            continue
        take = avail if avail < needed else needed
        lot_cost = q_money(take * Decimal(lot.unit_cost))

        lot.remaining_quantity = q_qty(avail - take)
        needed = q_qty(needed - take)
        total_cost = q_money(total_cost + lot_cost)

        db.add(
            CostAllocation(
                business_id=business_id,
                sale_transaction_id=sale_tx_id,
                sale_transaction_item_id=sale_item.id,
                purchase_lot_id=lot.id,
                allocated_quantity=take,
                reversed_quantity=ZERO_QTY,
                unit_cost=Decimal(lot.unit_cost),
                total_cost=lot_cost,
                is_reversed=False,
            )
        )

    incomplete = needed > ZERO_QTY
    if quantity_override is not None:
        sale_item.allocated_cost = q_money(Decimal(sale_item.allocated_cost) + total_cost)
    else:
        sale_item.allocated_cost = total_cost
    sale_item.has_incomplete_cost = incomplete
    return total_cost, incomplete


def create_sale_or_purchase(
    db: Session,
    business_id: uuid.UUID,
    user_id: uuid.UUID,
    tx_type: str,
    payload: SaleOrPurchaseCreate,
    lang: str = "en",
) -> Transaction:
    if payload.idempotency_key:
        existing = db.scalar(
            select(Transaction)
            .options(joinedload(Transaction.items), joinedload(Transaction.contact))
            .where(
                Transaction.business_id == business_id,
                Transaction.idempotency_key == payload.idempotency_key,
            )
        )
        if existing:
            return existing

    prefix = "SAL" if tx_type == "sale" else "PUR"
    tx_number = _next_tx_number(db, business_id, prefix)

    total_amount = ZERO_MONEY
    computed_items: List[tuple[Decimal, Decimal, Decimal, object]] = []
    for item_in in payload.items:
        qty = q_qty(item_in.quantity)
        rate = q_money(item_in.rate)
        line_total = q_money(qty * rate)
        total_amount = q_money(total_amount + line_total)
        computed_items.append((qty, rate, line_total, item_in))

    paid_amount = q_money(payload.paid_amount)
    if paid_amount > total_amount:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=t("paid_exceeds_total", lang),
        )
    outstanding = q_money(total_amount - paid_amount)
    pm = payload.payment_method or ("credit" if paid_amount == ZERO_MONEY else "cash")
    if paid_amount == ZERO_MONEY:
        pm = "credit"

    tx = Transaction(
        business_id=business_id,
        transaction_number=tx_number,
        transaction_type=tx_type,
        status=payload.status,
        transaction_date=payload.transaction_date,
        contact_id=payload.contact_id,
        total_amount=total_amount,
        paid_amount=paid_amount,
        outstanding_amount=outstanding,
        payment_method=pm,
        reference_number=payload.reference_number,
        notes=payload.notes,
        posted_at=datetime.now(timezone.utc) if payload.status == "posted" else None,
        created_by=user_id,
        idempotency_key=payload.idempotency_key,
    )
    db.add(tx)
    db.flush()

    total_cogs = ZERO_MONEY
    any_incomplete = False

    for qty, rate, line_total, item_in in computed_items:
        tx_item = TransactionItem(
            business_id=business_id,
            transaction_id=tx.id,
            product_id=item_in.product_id,
            item_name=item_in.item_name.strip(),
            specification=item_in.specification.strip() if item_in.specification else None,
            unit=item_in.unit.strip(),
            quantity=qty,
            returned_quantity=ZERO_QTY,
            rate=rate,
            line_total=line_total,
        )
        db.add(tx_item)
        db.flush()

        if payload.status == "posted":
            if tx_type == "purchase":
                db.add(
                    PurchaseLot(
                        business_id=business_id,
                        transaction_id=tx.id,
                        transaction_item_id=tx_item.id,
                        product_id=tx_item.product_id,
                        item_name_normalized=normalize_name(tx_item.item_name),
                        specification_normalized=normalize_name(tx_item.specification) if tx_item.specification else None,
                        unit=tx_item.unit,
                        purchase_date=payload.transaction_date,
                        unit_cost=rate,
                        initial_quantity=qty,
                        remaining_quantity=qty,
                        is_active=True,
                    )
                )
            elif tx_type == "sale":
                cost, incomplete = _allocate_fifo_for_sale_item(db, business_id, tx.id, tx_item)
                total_cogs = q_money(total_cogs + cost)
                if incomplete:
                    any_incomplete = True

    if payload.status == "posted":
        if tx_type == "sale":
            tx.total_cogs = total_cogs
            tx.gross_profit = q_money(total_amount - total_cogs)
            tx.has_incomplete_cost = any_incomplete
            tx.cost_status = "incomplete" if any_incomplete else "complete"

        if paid_amount > ZERO_MONEY:
            pay_type = "received" if tx_type == "sale" else "made"
            direction = "in" if tx_type == "sale" else "out"
            payment = Payment(
                business_id=business_id,
                transaction_id=tx.id,
                linked_invoice_id=tx.id,
                contact_id=payload.contact_id,
                payment_type=pay_type,
                payment_date=payload.transaction_date,
                amount=paid_amount,
                payment_method=pm,
                reference_number=payload.reference_number,
                notes=f"Immediate payment on {tx_number}",
            )
            db.add(payment)
            db.flush()
            _apply_cash_movement(
                db,
                business_id,
                tx.id,
                payment.id,
                payload.transaction_date,
                direction,
                paid_amount,
                pm,
                f"{'Receipt' if direction == 'in' else 'Payment'} on {tx_number}",
            )

    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action="post" if payload.status == "posted" else "create",
            entity_type="transaction",
            entity_id=tx.id,
            summary=f"{payload.status.title()} {tx_type} {tx_number} for ₹{total_amount}",
        )
    )
    db.commit()
    return db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items), joinedload(Transaction.contact))
        .where(Transaction.id == tx.id)
    )


def reconcile_sale_cost(
    db: Session,
    business_id: uuid.UUID,
    user_id: uuid.UUID,
    tx_id: uuid.UUID,
    lang: str = "en",
) -> Transaction:
    tx = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items))
        .where(
            Transaction.id == tx_id,
            Transaction.business_id == business_id,
            Transaction.status == "posted",
            Transaction.transaction_type == "sale",
        )
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", lang))
    if not tx.has_incomplete_cost:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("not_incomplete_cost", lang))

    prev_cogs = Decimal(tx.total_cogs)
    any_still_incomplete = False

    for item in tx.items:
        if not item.has_incomplete_cost:
            continue
        allocs = db.scalars(
            select(CostAllocation).where(
                CostAllocation.sale_transaction_item_id == item.id,
                CostAllocation.is_reversed.is_(False),
            )
        ).all()
        already_allocated = sum(
            (q_qty(Decimal(a.allocated_quantity) - Decimal(a.reversed_quantity)) for a in allocs),
            ZERO_QTY,
        )
        net_sold = q_qty(Decimal(item.quantity) - Decimal(item.returned_quantity))
        needed = q_qty(net_sold - already_allocated)
        if needed > ZERO_QTY:
            _, still_incomplete = _allocate_fifo_for_sale_item(
                db, business_id, tx.id, item, quantity_override=needed
            )
            if still_incomplete:
                any_still_incomplete = True
        else:
            item.has_incomplete_cost = False

    new_cogs = sum((Decimal(item.allocated_cost) for item in tx.items), ZERO_MONEY)
    tx.total_cogs = q_money(new_cogs)
    tx.gross_profit = q_money(Decimal(tx.total_amount) - tx.total_cogs)
    tx.has_incomplete_cost = any_still_incomplete
    tx.cost_status = "incomplete" if any_still_incomplete else "reconciled"

    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action="reconcile_cost",
            entity_type="transaction",
            entity_id=tx.id,
            summary=f"Reconciled FIFO cost for {tx.transaction_number}: COGS ₹{prev_cogs} -> ₹{tx.total_cogs} ({tx.cost_status})",
        )
    )
    db.commit()
    return db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items), joinedload(Transaction.contact))
        .where(Transaction.id == tx.id)
    )


def post_draft_transaction(
    db: Session, business_id: uuid.UUID, user_id: uuid.UUID, tx_id: uuid.UUID, lang: str = "en"
) -> Transaction:
    tx = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items))
        .where(Transaction.id == tx_id, Transaction.business_id == business_id)
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", lang))
    if tx.status != "draft":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft transactions can be posted")

    tx.status = "posted"
    tx.posted_at = datetime.now(timezone.utc)

    total_cogs = ZERO_MONEY
    any_incomplete = False
    for tx_item in tx.items:
        if tx.transaction_type == "purchase":
            db.add(
                PurchaseLot(
                    business_id=business_id,
                    transaction_id=tx.id,
                    transaction_item_id=tx_item.id,
                    product_id=tx_item.product_id,
                    item_name_normalized=normalize_name(tx_item.item_name),
                    specification_normalized=normalize_name(tx_item.specification) if tx_item.specification else None,
                    unit=tx_item.unit,
                    purchase_date=tx.transaction_date,
                    unit_cost=tx_item.rate,
                    initial_quantity=tx_item.quantity,
                    remaining_quantity=tx_item.quantity,
                    is_active=True,
                )
            )
        elif tx.transaction_type == "sale":
            cost, incomplete = _allocate_fifo_for_sale_item(db, business_id, tx.id, tx_item)
            total_cogs = q_money(total_cogs + cost)
            if incomplete:
                any_incomplete = True

    if tx.transaction_type == "sale":
        tx.total_cogs = total_cogs
        tx.gross_profit = q_money(Decimal(tx.total_amount) - total_cogs)
        tx.has_incomplete_cost = any_incomplete
        tx.cost_status = "incomplete" if any_incomplete else "complete"

    if Decimal(tx.paid_amount) > ZERO_MONEY and tx.transaction_type in ("sale", "purchase"):
        pay_type = "received" if tx.transaction_type == "sale" else "made"
        direction = "in" if tx.transaction_type == "sale" else "out"
        pm = tx.payment_method or "cash"
        payment = Payment(
            business_id=business_id,
            transaction_id=tx.id,
            linked_invoice_id=tx.id,
            contact_id=tx.contact_id,
            payment_type=pay_type,
            payment_date=tx.transaction_date,
            amount=tx.paid_amount,
            payment_method=pm,
            reference_number=tx.reference_number,
            notes=f"Immediate payment on {tx.transaction_number}",
        )
        db.add(payment)
        db.flush()
        _apply_cash_movement(
            db,
            business_id,
            tx.id,
            payment.id,
            tx.transaction_date,
            direction,
            Decimal(tx.paid_amount),
            pm,
            f"{'Receipt' if direction == 'in' else 'Payment'} on {tx.transaction_number}",
        )

    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action="post",
            entity_type="transaction",
            entity_id=tx.id,
            summary=f"Posted draft {tx.transaction_type} {tx.transaction_number}",
        )
    )
    db.commit()
    return db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items), joinedload(Transaction.contact))
        .where(Transaction.id == tx.id)
    )


def reconcile_sale_cost(
    db: Session,
    business_id: uuid.UUID,
    user_id: uuid.UUID,
    tx_id: uuid.UUID,
    lang: str = "en",
) -> Transaction:
    tx = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items))
        .where(
            Transaction.id == tx_id,
            Transaction.business_id == business_id,
            Transaction.status == "posted",
            Transaction.transaction_type == "sale",
        )
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", lang))
    if not tx.has_incomplete_cost:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("not_incomplete_cost", lang))

    prev_cogs = Decimal(tx.total_cogs)
    any_still_incomplete = False

    for item in tx.items:
        if not item.has_incomplete_cost:
            continue
        allocs = db.scalars(
            select(CostAllocation).where(
                CostAllocation.sale_transaction_item_id == item.id,
                CostAllocation.is_reversed.is_(False),
            )
        ).all()
        already_allocated = sum(
            (q_qty(Decimal(a.allocated_quantity) - Decimal(a.reversed_quantity)) for a in allocs),
            ZERO_QTY,
        )
        net_sold = q_qty(Decimal(item.quantity) - Decimal(item.returned_quantity))
        needed = q_qty(net_sold - already_allocated)
        if needed > ZERO_QTY:
            _, still_incomplete = _allocate_fifo_for_sale_item(
                db, business_id, tx.id, item, quantity_override=needed
            )
            if still_incomplete:
                any_still_incomplete = True
        else:
            item.has_incomplete_cost = False

    new_cogs = sum((Decimal(item.allocated_cost) for item in tx.items), ZERO_MONEY)
    tx.total_cogs = q_money(new_cogs)
    tx.gross_profit = q_money(Decimal(tx.total_amount) - tx.total_cogs)
    tx.has_incomplete_cost = any_still_incomplete
    tx.cost_status = "incomplete" if any_still_incomplete else "reconciled"

    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action="reconcile_cost",
            entity_type="transaction",
            entity_id=tx.id,
            summary=f"Reconciled FIFO cost for {tx.transaction_number}: COGS ₹{prev_cogs} -> ₹{tx.total_cogs} ({tx.cost_status})",
        )
    )
    db.commit()
    return db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items), joinedload(Transaction.contact))
        .where(Transaction.id == tx.id)
    )


def create_payment(
    db: Session,
    business_id: uuid.UUID,
    user_id: uuid.UUID,
    direction_type: str,  # "payment_received" or "payment_made"
    payload: PaymentCreate,
) -> Transaction:
    if payload.idempotency_key:
        existing = db.scalar(
            select(Transaction)
            .options(joinedload(Transaction.items), joinedload(Transaction.contact))
            .where(
                Transaction.business_id == business_id,
                Transaction.idempotency_key == payload.idempotency_key,
            )
        )
        if existing:
            return existing

    prefix = "REC" if direction_type == "payment_received" else "PAY"
    tx_number = _next_tx_number(db, business_id, prefix)
    amount = q_money(payload.amount)

    tx = Transaction(
        business_id=business_id,
        transaction_number=tx_number,
        transaction_type=direction_type,
        status="posted",
        transaction_date=payload.payment_date,
        contact_id=payload.contact_id,
        total_amount=amount,
        paid_amount=amount,
        outstanding_amount=ZERO_MONEY,
        payment_method=payload.payment_method,
        reference_number=payload.reference_number,
        notes=payload.notes,
        posted_at=datetime.now(timezone.utc),
        created_by=user_id,
        idempotency_key=payload.idempotency_key,
    )
    db.add(tx)
    db.flush()

    pay_type = "received" if direction_type == "payment_received" else "made"
    cash_dir = "in" if direction_type == "payment_received" else "out"

    payment = Payment(
        business_id=business_id,
        transaction_id=tx.id,
        linked_invoice_id=payload.linked_invoice_id,
        contact_id=payload.contact_id,
        payment_type=pay_type,
        payment_date=payload.payment_date,
        amount=amount,
        payment_method=payload.payment_method,
        reference_number=payload.reference_number,
        notes=payload.notes,
    )
    db.add(payment)
    db.flush()

    if payload.linked_invoice_id:
        inv = db.scalar(
            select(Transaction).where(
                Transaction.id == payload.linked_invoice_id,
                Transaction.business_id == business_id,
                Transaction.status == "posted",
            )
        )
        if inv:
            inv.outstanding_amount = max(ZERO_MONEY, q_money(Decimal(inv.outstanding_amount) - amount))

    _apply_cash_movement(
        db,
        business_id,
        tx.id,
        payment.id,
        payload.payment_date,
        cash_dir,
        amount,
        payload.payment_method,
        f"{'Payment Received' if cash_dir == 'in' else 'Payment Made'} ({tx_number})",
    )

    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action="post",
            entity_type="payment",
            entity_id=tx.id,
            summary=f"Recorded {direction_type} {tx_number} of ₹{amount} via {payload.payment_method}",
        )
    )
    db.commit()
    return db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items), joinedload(Transaction.contact))
        .where(Transaction.id == tx.id)
    )


def reconcile_sale_cost(
    db: Session,
    business_id: uuid.UUID,
    user_id: uuid.UUID,
    tx_id: uuid.UUID,
    lang: str = "en",
) -> Transaction:
    tx = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items))
        .where(
            Transaction.id == tx_id,
            Transaction.business_id == business_id,
            Transaction.status == "posted",
            Transaction.transaction_type == "sale",
        )
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", lang))
    if not tx.has_incomplete_cost:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("not_incomplete_cost", lang))

    prev_cogs = Decimal(tx.total_cogs)
    any_still_incomplete = False

    for item in tx.items:
        if not item.has_incomplete_cost:
            continue
        allocs = db.scalars(
            select(CostAllocation).where(
                CostAllocation.sale_transaction_item_id == item.id,
                CostAllocation.is_reversed.is_(False),
            )
        ).all()
        already_allocated = sum(
            (q_qty(Decimal(a.allocated_quantity) - Decimal(a.reversed_quantity)) for a in allocs),
            ZERO_QTY,
        )
        net_sold = q_qty(Decimal(item.quantity) - Decimal(item.returned_quantity))
        needed = q_qty(net_sold - already_allocated)
        if needed > ZERO_QTY:
            _, still_incomplete = _allocate_fifo_for_sale_item(
                db, business_id, tx.id, item, quantity_override=needed
            )
            if still_incomplete:
                any_still_incomplete = True
        else:
            item.has_incomplete_cost = False

    new_cogs = sum((Decimal(item.allocated_cost) for item in tx.items), ZERO_MONEY)
    tx.total_cogs = q_money(new_cogs)
    tx.gross_profit = q_money(Decimal(tx.total_amount) - tx.total_cogs)
    tx.has_incomplete_cost = any_still_incomplete
    tx.cost_status = "incomplete" if any_still_incomplete else "reconciled"

    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action="reconcile_cost",
            entity_type="transaction",
            entity_id=tx.id,
            summary=f"Reconciled FIFO cost for {tx.transaction_number}: COGS ₹{prev_cogs} -> ₹{tx.total_cogs} ({tx.cost_status})",
        )
    )
    db.commit()
    return db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items), joinedload(Transaction.contact))
        .where(Transaction.id == tx.id)
    )


def create_expense(
    db: Session,
    business_id: uuid.UUID,
    user_id: uuid.UUID,
    payload: ExpenseCreate,
) -> Transaction:
    if payload.idempotency_key:
        existing = db.scalar(
            select(Transaction)
            .options(joinedload(Transaction.items), joinedload(Transaction.contact))
            .where(
                Transaction.business_id == business_id,
                Transaction.idempotency_key == payload.idempotency_key,
            )
        )
        if existing:
            return existing

    tx_number = _next_tx_number(db, business_id, "EXP")
    amount = q_money(payload.amount)

    tx = Transaction(
        business_id=business_id,
        transaction_number=tx_number,
        transaction_type="expense",
        status="posted",
        transaction_date=payload.expense_date,
        total_amount=amount,
        paid_amount=amount,
        outstanding_amount=ZERO_MONEY,
        payment_method=payload.payment_method,
        reference_number=payload.reference_number,
        notes=f"{payload.category}: {payload.notes}" if payload.notes else payload.category,
        posted_at=datetime.now(timezone.utc),
        created_by=user_id,
        idempotency_key=payload.idempotency_key,
    )
    db.add(tx)
    db.flush()

    db.add(
        Expense(
            business_id=business_id,
            transaction_id=tx.id,
            expense_date=payload.expense_date,
            category=payload.category.strip(),
            amount=amount,
            payment_method=payload.payment_method,
            notes=payload.notes,
        )
    )

    _apply_cash_movement(
        db,
        business_id,
        tx.id,
        None,
        payload.expense_date,
        "out",
        amount,
        payload.payment_method,
        f"Expense: {payload.category} ({tx_number})",
    )

    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action="post",
            entity_type="expense",
            entity_id=tx.id,
            summary=f"Recorded expense {tx_number} ({payload.category}) ₹{amount}",
        )
    )
    db.commit()
    return db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items), joinedload(Transaction.contact))
        .where(Transaction.id == tx.id)
    )


def reconcile_sale_cost(
    db: Session,
    business_id: uuid.UUID,
    user_id: uuid.UUID,
    tx_id: uuid.UUID,
    lang: str = "en",
) -> Transaction:
    tx = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items))
        .where(
            Transaction.id == tx_id,
            Transaction.business_id == business_id,
            Transaction.status == "posted",
            Transaction.transaction_type == "sale",
        )
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", lang))
    if not tx.has_incomplete_cost:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("not_incomplete_cost", lang))

    prev_cogs = Decimal(tx.total_cogs)
    any_still_incomplete = False

    for item in tx.items:
        if not item.has_incomplete_cost:
            continue
        allocs = db.scalars(
            select(CostAllocation).where(
                CostAllocation.sale_transaction_item_id == item.id,
                CostAllocation.is_reversed.is_(False),
            )
        ).all()
        already_allocated = sum(
            (q_qty(Decimal(a.allocated_quantity) - Decimal(a.reversed_quantity)) for a in allocs),
            ZERO_QTY,
        )
        net_sold = q_qty(Decimal(item.quantity) - Decimal(item.returned_quantity))
        needed = q_qty(net_sold - already_allocated)
        if needed > ZERO_QTY:
            _, still_incomplete = _allocate_fifo_for_sale_item(
                db, business_id, tx.id, item, quantity_override=needed
            )
            if still_incomplete:
                any_still_incomplete = True
        else:
            item.has_incomplete_cost = False

    new_cogs = sum((Decimal(item.allocated_cost) for item in tx.items), ZERO_MONEY)
    tx.total_cogs = q_money(new_cogs)
    tx.gross_profit = q_money(Decimal(tx.total_amount) - tx.total_cogs)
    tx.has_incomplete_cost = any_still_incomplete
    tx.cost_status = "incomplete" if any_still_incomplete else "reconciled"

    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action="reconcile_cost",
            entity_type="transaction",
            entity_id=tx.id,
            summary=f"Reconciled FIFO cost for {tx.transaction_number}: COGS ₹{prev_cogs} -> ₹{tx.total_cogs} ({tx.cost_status})",
        )
    )
    db.commit()
    return db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items), joinedload(Transaction.contact))
        .where(Transaction.id == tx.id)
    )


def create_return(
    db: Session,
    business_id: uuid.UUID,
    user_id: uuid.UUID,
    payload: ReturnCreate,
    lang: str = "en",
) -> Transaction:
    if payload.idempotency_key:
        existing = db.scalar(
            select(Transaction)
            .options(joinedload(Transaction.items), joinedload(Transaction.contact))
            .where(
                Transaction.business_id == business_id,
                Transaction.idempotency_key == payload.idempotency_key,
            )
        )
        if existing:
            return existing

    orig_tx = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items))
        .where(
            Transaction.id == payload.original_transaction_id,
            Transaction.business_id == business_id,
            Transaction.status == "posted",
        )
    )
    if not orig_tx or orig_tx.transaction_type not in ("sale", "purchase"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", lang))

    if payload.settlement_type in ("cash_refund", "bank_refund") and Decimal(orig_tx.outstanding_amount) > ZERO_MONEY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=t("refund_exceeds_credit", lang),
        )

    is_sales_return = orig_tx.transaction_type == "sale"
    return_type = "sales_return" if is_sales_return else "purchase_return"
    tx_number = _next_tx_number(db, business_id, "SRN" if is_sales_return else "PRN")

    orig_items_map = {item.id: item for item in orig_tx.items}
    total_return_amount = ZERO_MONEY
    total_reversed_cost = ZERO_MONEY

    ret_tx = Transaction(
        business_id=business_id,
        transaction_number=tx_number,
        transaction_type=return_type,
        status="posted",
        transaction_date=payload.return_date,
        contact_id=orig_tx.contact_id,
        payment_method="cash" if payload.settlement_type == "cash_refund" else ("bank_transfer" if payload.settlement_type == "bank_refund" else "credit"),
        notes=payload.reason or f"Return against {orig_tx.transaction_number}",
        posted_at=datetime.now(timezone.utc),
        created_by=user_id,
        idempotency_key=payload.idempotency_key,
    )
    db.add(ret_tx)
    db.flush()

    ret_record = Return(
        business_id=business_id,
        transaction_id=ret_tx.id,
        original_transaction_id=orig_tx.id,
        contact_id=orig_tx.contact_id,
        return_type=return_type,
        return_date=payload.return_date,
        settlement_type=payload.settlement_type,
        reason=payload.reason,
    )
    db.add(ret_record)
    db.flush()

    for r_item_in in payload.items:
        orig_item = orig_items_map.get(r_item_in.original_transaction_item_id)
        if not orig_item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", lang))

        ret_qty = q_qty(r_item_in.returned_quantity)
        remaining_returnable = q_qty(Decimal(orig_item.quantity) - Decimal(orig_item.returned_quantity))
        if ret_qty > remaining_returnable:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=t("insufficient_return_qty", lang),
            )

        orig_item.returned_quantity = q_qty(Decimal(orig_item.returned_quantity) + ret_qty)
        line_total = q_money(ret_qty * Decimal(orig_item.rate))
        total_return_amount = q_money(total_return_amount + line_total)

        reversed_cost = ZERO_MONEY
        if is_sales_return:
            allocs = db.scalars(
                select(CostAllocation)
                .where(
                    CostAllocation.sale_transaction_item_id == orig_item.id,
                    CostAllocation.is_reversed.is_(False),
                )
                .order_by(CostAllocation.created_at.desc())
            ).all()
            to_restore = ret_qty
            for alloc in allocs:
                if to_restore <= ZERO_QTY:
                    break
                alloc_avail = q_qty(Decimal(alloc.allocated_quantity) - Decimal(alloc.reversed_quantity))
                if alloc_avail <= ZERO_QTY:
                    continue
                restore_qty = alloc_avail if alloc_avail < to_restore else to_restore
                cost_part = q_money(restore_qty * Decimal(alloc.unit_cost))

                alloc.reversed_quantity = q_qty(Decimal(alloc.reversed_quantity) + restore_qty)
                if alloc.reversed_quantity >= alloc.allocated_quantity:
                    alloc.is_reversed = True

                lot = db.get(PurchaseLot, alloc.purchase_lot_id)
                if lot:
                    lot.remaining_quantity = q_qty(Decimal(lot.remaining_quantity) + restore_qty)

                reversed_cost = q_money(reversed_cost + cost_part)
                to_restore = q_qty(to_restore - restore_qty)

            total_reversed_cost = q_money(total_reversed_cost + reversed_cost)
        else:
            lot = db.scalar(
                select(PurchaseLot).where(PurchaseLot.transaction_item_id == orig_item.id)
            )
            if lot:
                lot.remaining_quantity = max(ZERO_QTY, q_qty(Decimal(lot.remaining_quantity) - ret_qty))
                reversed_cost = q_money(ret_qty * Decimal(lot.unit_cost))
                total_reversed_cost = q_money(total_reversed_cost + reversed_cost)

        db.add(
            TransactionItem(
                business_id=business_id,
                transaction_id=ret_tx.id,
                product_id=orig_item.product_id,
                item_name=orig_item.item_name,
                specification=orig_item.specification,
                unit=orig_item.unit,
                quantity=ret_qty,
                rate=orig_item.rate,
                line_total=line_total,
                allocated_cost=reversed_cost,
            )
        )
        db.add(
            ReturnItem(
                business_id=business_id,
                return_id=ret_record.id,
                original_transaction_item_id=orig_item.id,
                returned_quantity=ret_qty,
                unit_rate=orig_item.rate,
                line_total=line_total,
                reversed_cost=reversed_cost,
            )
        )

    ret_tx.total_amount = total_return_amount
    ret_tx.total_cogs = total_reversed_cost
    ret_tx.gross_profit = q_money(total_return_amount - total_reversed_cost) if is_sales_return else ZERO_MONEY

    ret_record.total_amount = total_return_amount
    if payload.settlement_type in ("cash_refund", "bank_refund"):
        ret_record.refund_amount = total_return_amount
        ret_tx.paid_amount = total_return_amount
        pm = "cash" if payload.settlement_type == "cash_refund" else "bank_transfer"
        cash_dir = "out" if is_sales_return else "in"
        pay_type = "refund_out" if is_sales_return else "refund_in"
        payment = Payment(
            business_id=business_id,
            transaction_id=ret_tx.id,
            linked_invoice_id=orig_tx.id,
            contact_id=orig_tx.contact_id,
            payment_type=pay_type,
            payment_date=payload.return_date,
            amount=total_return_amount,
            payment_method=pm,
            notes=f"Refund for {tx_number}",
        )
        db.add(payment)
        db.flush()
        _apply_cash_movement(
            db,
            business_id,
            ret_tx.id,
            payment.id,
            payload.return_date,
            cash_dir,
            total_return_amount,
            pm,
            f"Refund for {tx_number}",
        )
    else:
        orig_tx.outstanding_amount = max(
            ZERO_MONEY, q_money(Decimal(orig_tx.outstanding_amount) - total_return_amount)
        )

    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action="post",
            entity_type="return",
            entity_id=ret_tx.id,
            summary=f"Recorded {return_type} {tx_number} against {orig_tx.transaction_number} for ₹{total_return_amount}",
        )
    )
    db.commit()
    return db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items), joinedload(Transaction.contact))
        .where(Transaction.id == ret_tx.id)
    )


def reverse_transaction(
    db: Session,
    business_id: uuid.UUID,
    user_id: uuid.UUID,
    tx_id: uuid.UUID,
    reason: str,
    lang: str = "en",
) -> Transaction:
    tx = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items))
        .where(Transaction.id == tx_id, Transaction.business_id == business_id)
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", lang))
    if tx.status == "reversed":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("already_reversed", lang))

    tx.status = "reversed"
    tx.reversal_reason = reason

    # Reverse any cash entries linked to this transaction
    cash_entries = db.scalars(
        select(CashAccountEntry).where(CashAccountEntry.transaction_id == tx.id)
    ).all()
    for ce in cash_entries:
        opposite_dir = "out" if ce.direction == "in" else "in"
        _apply_cash_movement(
            db,
            business_id,
            tx.id,
            ce.payment_id,
            tx.transaction_date,
            opposite_dir,
            Decimal(ce.amount),
            ce.payment_method,
            f"Reversal of {tx.transaction_number}: {reason}",
        )

    # Reverse FIFO cost allocations if sale
    if tx.transaction_type == "sale":
        allocs = db.scalars(
            select(CostAllocation).where(
                CostAllocation.sale_transaction_id == tx.id,
                CostAllocation.is_reversed.is_(False),
            )
        ).all()
        for alloc in allocs:
            rem = q_qty(Decimal(alloc.allocated_quantity) - Decimal(alloc.reversed_quantity))
            if rem > ZERO_QTY:
                lot = db.get(PurchaseLot, alloc.purchase_lot_id)
                if lot:
                    lot.remaining_quantity = q_qty(Decimal(lot.remaining_quantity) + rem)
                alloc.reversed_quantity = alloc.allocated_quantity
                alloc.is_reversed = True
    elif tx.transaction_type == "purchase":
        lots = db.scalars(select(PurchaseLot).where(PurchaseLot.transaction_id == tx.id)).all()
        for lot in lots:
            lot.is_active = False
            lot.remaining_quantity = ZERO_QTY

    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action="reverse",
            entity_type="transaction",
            entity_id=tx.id,
            summary=f"Reversed {tx.transaction_number}: {reason}",
        )
    )
    db.commit()
    return db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items), joinedload(Transaction.contact))
        .where(Transaction.id == tx.id)
    )


def reconcile_sale_cost(
    db: Session,
    business_id: uuid.UUID,
    user_id: uuid.UUID,
    tx_id: uuid.UUID,
    lang: str = "en",
) -> Transaction:
    tx = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items))
        .where(
            Transaction.id == tx_id,
            Transaction.business_id == business_id,
            Transaction.status == "posted",
            Transaction.transaction_type == "sale",
        )
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=t("not_found", lang))
    if not tx.has_incomplete_cost:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=t("not_incomplete_cost", lang))

    prev_cogs = Decimal(tx.total_cogs)
    any_still_incomplete = False

    for item in tx.items:
        if not item.has_incomplete_cost:
            continue
        allocs = db.scalars(
            select(CostAllocation).where(
                CostAllocation.sale_transaction_item_id == item.id,
                CostAllocation.is_reversed.is_(False),
            )
        ).all()
        already_allocated = sum(
            (q_qty(Decimal(a.allocated_quantity) - Decimal(a.reversed_quantity)) for a in allocs),
            ZERO_QTY,
        )
        net_sold = q_qty(Decimal(item.quantity) - Decimal(item.returned_quantity))
        needed = q_qty(net_sold - already_allocated)
        if needed > ZERO_QTY:
            _, still_incomplete = _allocate_fifo_for_sale_item(
                db, business_id, tx.id, item, quantity_override=needed
            )
            if still_incomplete:
                any_still_incomplete = True
        else:
            item.has_incomplete_cost = False

    new_cogs = sum((Decimal(item.allocated_cost) for item in tx.items), ZERO_MONEY)
    tx.total_cogs = q_money(new_cogs)
    tx.gross_profit = q_money(Decimal(tx.total_amount) - tx.total_cogs)
    tx.has_incomplete_cost = any_still_incomplete
    tx.cost_status = "incomplete" if any_still_incomplete else "reconciled"

    db.add(
        AuditLog(
            business_id=business_id,
            user_id=user_id,
            action="reconcile_cost",
            entity_type="transaction",
            entity_id=tx.id,
            summary=f"Reconciled FIFO cost for {tx.transaction_number}: COGS ₹{prev_cogs} -> ₹{tx.total_cogs} ({tx.cost_status})",
        )
    )
    db.commit()
    return db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.items), joinedload(Transaction.contact))
        .where(Transaction.id == tx.id)
    )
