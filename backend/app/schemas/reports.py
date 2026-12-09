from datetime import date
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel


class DailyKhataOut(BaseModel):
    date: date
    opening_cash: Decimal
    cash_in: Decimal
    cash_out: Decimal
    closing_cash: Decimal
    opening_bank: Decimal
    bank_in: Decimal
    bank_out: Decimal
    closing_bank: Decimal
    total_sales: Decimal
    total_purchases: Decimal
    total_expenses: Decimal
    total_customer_collections: Decimal
    total_supplier_payments: Decimal
    transactions: List[dict]


class TrendPoint(BaseModel):
    label: str
    sales: Decimal
    purchases: Decimal
    gross_profit: Decimal
    net_profit: Decimal


class TopContactMetric(BaseModel):
    contact_id: str
    name: str
    total_amount: Decimal
    outstanding: Decimal


class TopProductMetric(BaseModel):
    item_name: str
    quantity: Decimal
    unit: str
    revenue: Decimal
    gross_profit: Decimal


class DashboardOut(BaseModel):
    total_sales_month: Decimal
    total_purchases_month: Decimal
    gross_profit_month: Decimal
    verified_gross_profit: Decimal = Decimal("0.00")
    provisional_gross_profit: Decimal = Decimal("0.00")
    incomplete_cost_sales: Decimal = Decimal("0.00")
    incomplete_cost_count: int = 0
    net_profit_month: Decimal
    customer_receivables: Decimal
    supplier_payables: Decimal
    cash_balance: Decimal
    bank_balance: Decimal
    recent_transactions: List[dict]
    top_customers: List[TopContactMetric]
    top_products: List[TopProductMetric]
    trends: List[TrendPoint]
    pending_payments_count: int


class OpeningBalanceUpdate(BaseModel):
    opening_cash: Optional[Decimal] = None
    opening_bank: Optional[Decimal] = None
    as_of_date: Optional[date] = None
