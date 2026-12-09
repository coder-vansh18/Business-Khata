from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Optional
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.base import ZERO_MONEY, ZERO_QTY
from app.models.contact import Contact
from app.models.payment import CashAccount, CashAccountEntry
from app.models.transaction import Transaction, TransactionItem
from app.schemas.reports import (
    DailyKhataOut,
    DashboardOut,
    TopContactMetric,
    TopProductMetric,
    TrendPoint,
)
from app.services.accounting_service import q_money
from app.services.contact_service import list_contacts


def _get_account_opening_before(
    db: Session, business_id: uuid.UUID, account_type: str, target_date: date
) -> tuple[Decimal, Decimal, Decimal]:
    """Returns (opening_before_date, in_on_date, out_on_date)."""
    acc = db.scalar(
        select(CashAccount).where(
            CashAccount.business_id == business_id,
            CashAccount.account_type == account_type,
        )
    )
    if not acc:
        return ZERO_MONEY, ZERO_MONEY, ZERO_MONEY

    opening = Decimal(acc.opening_balance)
    entries = db.scalars(
        select(CashAccountEntry).where(
            CashAccountEntry.business_id == business_id,
            CashAccountEntry.cash_account_id == acc.id,
            CashAccountEntry.entry_date <= target_date,
        )
    ).all()

    in_today = ZERO_MONEY
    out_today = ZERO_MONEY
    for e in entries:
        amt = Decimal(e.amount)
        if e.entry_date < target_date:
            opening += amt if e.direction == "in" else -amt
        elif e.entry_date == target_date:
            if e.direction == "in":
                in_today += amt
            else:
                out_today += amt

    return q_money(opening), q_money(in_today), q_money(out_today)


def get_daily_khata(db: Session, business_id: uuid.UUID, target_date: date) -> DailyKhataOut:
    op_cash, cash_in, cash_out = _get_account_opening_before(db, business_id, "cash", target_date)
    op_bank, bank_in, bank_out = _get_account_opening_before(db, business_id, "bank", target_date)

    txs = db.scalars(
        select(Transaction)
        .options(joinedload(Transaction.contact))
        .where(
            Transaction.business_id == business_id,
            Transaction.transaction_date == target_date,
            Transaction.status == "posted",
        )
        .order_by(Transaction.created_at.desc())
    ).all()

    total_sales = ZERO_MONEY
    total_purchases = ZERO_MONEY
    total_expenses = ZERO_MONEY
    total_collections = ZERO_MONEY
    total_supplier_payments = ZERO_MONEY
    tx_list = []

    for tx in txs:
        amt = Decimal(tx.total_amount)
        paid = Decimal(tx.paid_amount)
        if tx.transaction_type == "sale":
            total_sales += amt
            total_collections += paid
        elif tx.transaction_type == "purchase":
            total_purchases += amt
            total_supplier_payments += paid
        elif tx.transaction_type == "expense":
            total_expenses += amt
        elif tx.transaction_type == "payment_received":
            total_collections += amt
        elif tx.transaction_type == "payment_made":
            total_supplier_payments += amt

        tx_list.append(
            {
                "id": str(tx.id),
                "transaction_number": tx.transaction_number,
                "transaction_type": tx.transaction_type,
                "contact_name": tx.contact.name if tx.contact else None,
                "total_amount": str(tx.total_amount),
                "paid_amount": str(tx.paid_amount),
                "payment_method": tx.payment_method,
                "notes": tx.notes,
            }
        )

    return DailyKhataOut(
        date=target_date,
        opening_cash=op_cash,
        cash_in=cash_in,
        cash_out=cash_out,
        closing_cash=q_money(op_cash + cash_in - cash_out),
        opening_bank=op_bank,
        bank_in=bank_in,
        bank_out=bank_out,
        closing_bank=q_money(op_bank + bank_in - bank_out),
        total_sales=q_money(total_sales),
        total_purchases=q_money(total_purchases),
        total_expenses=q_money(total_expenses),
        total_customer_collections=q_money(total_collections),
        total_supplier_payments=q_money(total_supplier_payments),
        transactions=tx_list,
    )


def get_dashboard_metrics(db: Session, business_id: uuid.UUID, today: date) -> DashboardOut:
    month_start = today.replace(day=1)

    txs_month = db.scalars(
        select(Transaction)
        .options(joinedload(Transaction.contact), joinedload(Transaction.items))
        .where(
            Transaction.business_id == business_id,
            Transaction.status == "posted",
            Transaction.transaction_date >= month_start,
            Transaction.transaction_date <= today,
        )
    ).unique().all()

    sales_month = ZERO_MONEY
    sales_returns_month = ZERO_MONEY
    purchases_month = ZERO_MONEY
    purchase_returns_month = ZERO_MONEY
    cogs_month = ZERO_MONEY
    reversed_cogs_month = ZERO_MONEY
    expenses_month = ZERO_MONEY
    verified_sales = ZERO_MONEY
    verified_cogs = ZERO_MONEY
    incomplete_sales = ZERO_MONEY
    incomplete_cogs = ZERO_MONEY
    incomplete_count = 0

    customer_sales: Dict[str, tuple[str, Decimal]] = {}
    product_stats: Dict[str, dict] = {}
    daily_buckets: Dict[date, dict] = defaultdict(
        lambda: {"sales": ZERO_MONEY, "purchases": ZERO_MONEY, "cogs": ZERO_MONEY, "expenses": ZERO_MONEY}
    )

    for tx in txs_month:
        amt = Decimal(tx.total_amount)
        if tx.transaction_type == "sale":
            sales_month += amt
            cogs_month += Decimal(tx.total_cogs)
            if tx.has_incomplete_cost:
                incomplete_sales += amt
                incomplete_cogs += Decimal(tx.total_cogs)
                incomplete_count += 1
            else:
                verified_sales += amt
                verified_cogs += Decimal(tx.total_cogs)
            daily_buckets[tx.transaction_date]["sales"] += amt
            daily_buckets[tx.transaction_date]["cogs"] += Decimal(tx.total_cogs)
            if tx.contact:
                cid = str(tx.contact.id)
                prev_name, prev_amt = customer_sales.get(cid, (tx.contact.name, ZERO_MONEY))
                customer_sales[cid] = (prev_name, prev_amt + amt)
            for item in tx.items:
                key = f"{item.item_name}|{item.unit}"
                if key not in product_stats:
                    product_stats[key] = {
                        "item_name": item.item_name,
                        "unit": item.unit,
                        "quantity": ZERO_QTY,
                        "revenue": ZERO_MONEY,
                        "cost": ZERO_MONEY,
                    }
                product_stats[key]["quantity"] += Decimal(item.quantity)
                product_stats[key]["revenue"] += Decimal(item.line_total)
                product_stats[key]["cost"] += Decimal(item.allocated_cost)
        elif tx.transaction_type == "sales_return":
            sales_returns_month += amt
            reversed_cogs_month += Decimal(tx.total_cogs)
            daily_buckets[tx.transaction_date]["sales"] -= amt
            daily_buckets[tx.transaction_date]["cogs"] -= Decimal(tx.total_cogs)
        elif tx.transaction_type == "purchase":
            purchases_month += amt
            daily_buckets[tx.transaction_date]["purchases"] += amt
        elif tx.transaction_type == "purchase_return":
            purchase_returns_month += amt
            daily_buckets[tx.transaction_date]["purchases"] -= amt
        elif tx.transaction_type == "expense":
            expenses_month += amt
            daily_buckets[tx.transaction_date]["expenses"] += amt

    net_sales = q_money(sales_month - sales_returns_month)
    net_purchases = q_money(purchases_month - purchase_returns_month)
    net_cogs = q_money(cogs_month - reversed_cogs_month)
    verified_gross_profit = q_money((verified_sales - sales_returns_month) - (verified_cogs - reversed_cogs_month))
    provisional_gross_profit = q_money(incomplete_sales - incomplete_cogs)
    gross_profit = verified_gross_profit
    net_profit = q_money(verified_gross_profit - expenses_month)

    contacts = list_contacts(db, business_id)
    total_receivables = sum((c.current_receivable for c in contacts), ZERO_MONEY)
    total_payables = sum((c.current_payable for c in contacts), ZERO_MONEY)
    pending_count = sum(1 for c in contacts if c.current_receivable > ZERO_MONEY or c.current_payable > ZERO_MONEY)

    contact_outstanding = {str(c.id): c.current_receivable for c in contacts}
    top_customers = [
        TopContactMetric(
            contact_id=cid,
            name=name,
            total_amount=q_money(amt),
            outstanding=contact_outstanding.get(cid, ZERO_MONEY),
        )
        for cid, (name, amt) in sorted(customer_sales.items(), key=lambda x: x[1][1], reverse=True)[:5]
    ]

    top_products = [
        TopProductMetric(
            item_name=v["item_name"],
            quantity=v["quantity"],
            unit=v["unit"],
            revenue=q_money(v["revenue"]),
            gross_profit=q_money(v["revenue"] - v["cost"]),
        )
        for v in sorted(product_stats.values(), key=lambda x: x["revenue"], reverse=True)[:5]
    ]

    cash_acc = db.scalar(
        select(CashAccount).where(CashAccount.business_id == business_id, CashAccount.account_type == "cash")
    )
    bank_acc = db.scalar(
        select(CashAccount).where(CashAccount.business_id == business_id, CashAccount.account_type == "bank")
    )

    recent_txs = db.scalars(
        select(Transaction)
        .options(joinedload(Transaction.contact))
        .where(Transaction.business_id == business_id, Transaction.status == "posted")
        .order_by(Transaction.transaction_date.desc(), Transaction.created_at.desc())
        .limit(8)
    ).all()

    recent_list = [
        {
            "id": str(tx.id),
            "transaction_number": tx.transaction_number,
            "transaction_type": tx.transaction_type,
            "transaction_date": tx.transaction_date.isoformat(),
            "contact_name": tx.contact.name if tx.contact else None,
            "total_amount": str(tx.total_amount),
            "paid_amount": str(tx.paid_amount),
            "outstanding_amount": str(tx.outstanding_amount),
            "payment_method": tx.payment_method,
        }
        for tx in recent_txs
    ]

    # Last 7 days trend
    trends: List[TrendPoint] = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        b = daily_buckets[d]
        gp = q_money(b["sales"] - b["cogs"])
        np = q_money(gp - b["expenses"])
        trends.append(
            TrendPoint(
                label=d.strftime("%d/%m"),
                sales=q_money(b["sales"]),
                purchases=q_money(b["purchases"]),
                gross_profit=gp,
                net_profit=np,
            )
        )

    return DashboardOut(
        total_sales_month=net_sales,
        total_purchases_month=net_purchases,
        gross_profit_month=gross_profit,
        verified_gross_profit=verified_gross_profit,
        provisional_gross_profit=provisional_gross_profit,
        incomplete_cost_sales=q_money(incomplete_sales),
        incomplete_cost_count=incomplete_count,
        net_profit_month=net_profit,
        customer_receivables=q_money(total_receivables),
        supplier_payables=q_money(total_payables),
        cash_balance=q_money(Decimal(cash_acc.current_balance)) if cash_acc else ZERO_MONEY,
        bank_balance=q_money(Decimal(bank_acc.current_balance)) if bank_acc else ZERO_MONEY,
        recent_transactions=recent_list,
        top_customers=top_customers,
        top_products=top_products,
        trends=trends,
        pending_payments_count=pending_count,
    )


def get_comprehensive_report(
    db: Session,
    business_id: uuid.UUID,
    start_date: date,
    end_date: date,
) -> dict:
    txs = db.scalars(
        select(Transaction)
        .options(joinedload(Transaction.contact), joinedload(Transaction.items))
        .where(
            Transaction.business_id == business_id,
            Transaction.status == "posted",
            Transaction.transaction_date >= start_date,
            Transaction.transaction_date <= end_date,
        )
        .order_by(Transaction.transaction_date.asc())
    ).unique().all()

    gross_sales = ZERO_MONEY
    sales_returns = ZERO_MONEY
    gross_purchases = ZERO_MONEY
    purchase_returns = ZERO_MONEY
    cogs = ZERO_MONEY
    reversed_cogs = ZERO_MONEY
    expenses = ZERO_MONEY
    collections = ZERO_MONEY
    supplier_payments = ZERO_MONEY
    verified_sales = ZERO_MONEY
    verified_cogs = ZERO_MONEY
    incomplete_sales = ZERO_MONEY
    incomplete_cogs = ZERO_MONEY
    incomplete_count = 0

    sales_rows = []
    purchase_rows = []
    product_map: Dict[str, dict] = {}
    daily_map: Dict[date, dict] = defaultdict(
        lambda: {"sales": ZERO_MONEY, "purchases": ZERO_MONEY, "expenses": ZERO_MONEY, "cogs": ZERO_MONEY}
    )

    for tx in txs:
        amt = Decimal(tx.total_amount)
        if tx.transaction_type == "sale":
            gross_sales += amt
            cogs += Decimal(tx.total_cogs)
            if tx.has_incomplete_cost:
                incomplete_sales += amt
                incomplete_cogs += Decimal(tx.total_cogs)
                incomplete_count += 1
            else:
                verified_sales += amt
                verified_cogs += Decimal(tx.total_cogs)
            collections += Decimal(tx.paid_amount)
            daily_map[tx.transaction_date]["sales"] += amt
            daily_map[tx.transaction_date]["cogs"] += Decimal(tx.total_cogs)
            sales_rows.append(
                {
                    "id": str(tx.id),
                    "transaction_number": tx.transaction_number,
                    "date": tx.transaction_date.isoformat(),
                    "contact_name": tx.contact.name if tx.contact else "Walk-in",
                    "total_amount": str(tx.total_amount),
                    "paid_amount": str(tx.paid_amount),
                    "outstanding_amount": str(tx.outstanding_amount),
                    "cogs": str(tx.total_cogs),
                    "gross_profit": str(tx.gross_profit),
                    "has_incomplete_cost": tx.has_incomplete_cost,
                    "cost_status": tx.cost_status,
                }
            )
            for item in tx.items:
                k = f"{item.item_name}|{item.unit}"
                if k not in product_map:
                    product_map[k] = {
                        "item_name": item.item_name,
                        "unit": item.unit,
                        "quantity": ZERO_QTY,
                        "sales_amount": ZERO_MONEY,
                        "cogs": ZERO_MONEY,
                        "gross_profit": ZERO_MONEY,
                    }
                product_map[k]["quantity"] += Decimal(item.quantity)
                product_map[k]["sales_amount"] += Decimal(item.line_total)
                product_map[k]["cogs"] += Decimal(item.allocated_cost)
                product_map[k]["gross_profit"] = q_money(product_map[k]["sales_amount"] - product_map[k]["cogs"])
        elif tx.transaction_type == "sales_return":
            sales_returns += amt
            reversed_cogs += Decimal(tx.total_cogs)
            daily_map[tx.transaction_date]["sales"] -= amt
            daily_map[tx.transaction_date]["cogs"] -= Decimal(tx.total_cogs)
        elif tx.transaction_type == "purchase":
            gross_purchases += amt
            supplier_payments += Decimal(tx.paid_amount)
            daily_map[tx.transaction_date]["purchases"] += amt
            purchase_rows.append(
                {
                    "transaction_number": tx.transaction_number,
                    "date": tx.transaction_date.isoformat(),
                    "contact_name": tx.contact.name if tx.contact else "Supplier",
                    "total_amount": str(tx.total_amount),
                    "paid_amount": str(tx.paid_amount),
                    "outstanding_amount": str(tx.outstanding_amount),
                }
            )
        elif tx.transaction_type == "purchase_return":
            purchase_returns += amt
            daily_map[tx.transaction_date]["purchases"] -= amt
        elif tx.transaction_type == "expense":
            expenses += amt
            daily_map[tx.transaction_date]["expenses"] += amt
        elif tx.transaction_type == "payment_received":
            collections += amt
        elif tx.transaction_type == "payment_made":
            supplier_payments += amt

    net_sales = q_money(gross_sales - sales_returns)
    net_purchases = q_money(gross_purchases - purchase_returns)
    net_cogs = q_money(cogs - reversed_cogs)
    verified_gross_profit = q_money((verified_sales - sales_returns) - (verified_cogs - reversed_cogs))
    provisional_gross_profit = q_money(incomplete_sales - incomplete_cogs)
    gross_profit = verified_gross_profit
    net_profit = q_money(verified_gross_profit - expenses)

    contacts = list_contacts(db, business_id)
    customer_outstanding = [
        {"id": str(c.id), "name": c.name, "phone": c.phone, "amount": str(c.current_receivable)}
        for c in contacts
        if c.current_receivable > ZERO_MONEY
    ]
    supplier_outstanding = [
        {"id": str(c.id), "name": c.name, "phone": c.phone, "amount": str(c.current_payable)}
        for c in contacts
        if c.current_payable > ZERO_MONEY
    ]

    cash_acc = db.scalar(
        select(CashAccount).where(CashAccount.business_id == business_id, CashAccount.account_type == "cash")
    )
    bank_acc = db.scalar(
        select(CashAccount).where(CashAccount.business_id == business_id, CashAccount.account_type == "bank")
    )

    cash_entries = db.scalars(
        select(CashAccountEntry).where(
            CashAccountEntry.business_id == business_id,
            CashAccountEntry.entry_date >= start_date,
            CashAccountEntry.entry_date <= end_date,
        )
    ).all()
    cash_in_period = sum((Decimal(e.amount) for e in cash_entries if e.direction == "in"), ZERO_MONEY)
    cash_out_period = sum((Decimal(e.amount) for e in cash_entries if e.direction == "out"), ZERO_MONEY)

    daily_summary = [
        {
            "date": d.isoformat(),
            "sales": str(q_money(v["sales"])),
            "purchases": str(q_money(v["purchases"])),
            "expenses": str(q_money(v["expenses"])),
            "gross_profit": str(q_money(v["sales"] - v["cogs"])),
            "net_profit": str(q_money(v["sales"] - v["cogs"] - v["expenses"])),
        }
        for d, v in sorted(daily_map.items())
    ]

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "summary": {
            "gross_sales": str(q_money(gross_sales)),
            "sales_returns": str(q_money(sales_returns)),
            "net_sales": str(net_sales),
            "gross_purchases": str(q_money(gross_purchases)),
            "purchase_returns": str(q_money(purchase_returns)),
            "net_purchases": str(net_purchases),
            "cogs": str(net_cogs),
            "verified_gross_profit": str(verified_gross_profit),
            "provisional_gross_profit": str(provisional_gross_profit),
            "incomplete_cost_sales": str(q_money(incomplete_sales)),
            "incomplete_cost_count": incomplete_count,
            "gross_profit": str(gross_profit),
            "expenses": str(q_money(expenses)),
            "net_profit": str(net_profit),
            "customer_collections": str(q_money(collections)),
            "supplier_payments": str(q_money(supplier_payments)),
            "cash_inflow": str(q_money(cash_in_period)),
            "cash_outflow": str(q_money(cash_out_period)),
            "net_cash_flow": str(q_money(cash_in_period - cash_out_period)),
            "cash_balance": str(q_money(Decimal(cash_acc.current_balance))) if cash_acc else "0.00",
            "bank_balance": str(q_money(Decimal(bank_acc.current_balance))) if bank_acc else "0.00",
        },
        "sales_rows": sales_rows,
        "purchase_rows": purchase_rows,
        "product_rows": [
            {
                "item_name": v["item_name"],
                "unit": v["unit"],
                "quantity": str(v["quantity"]),
                "sales_amount": str(q_money(v["sales_amount"])),
                "cogs": str(q_money(v["cogs"])),
                "gross_profit": str(q_money(v["gross_profit"])),
            }
            for v in sorted(product_map.values(), key=lambda x: x["sales_amount"], reverse=True)
        ],
        "customer_outstanding": customer_outstanding,
        "supplier_outstanding": supplier_outstanding,
        "daily_summary": daily_summary,
    }
