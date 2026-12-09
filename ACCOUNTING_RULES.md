# Accounting Rules — Business Khata

## 1. Decimal Precision
- All monetary amounts use `NUMERIC(14, 2)` (`Decimal` with `ROUND_HALF_UP`).
- All quantities use `NUMERIC(14, 4)`.
- Floating-point arithmetic is never used for financial calculations.

## 2. Revenue, Purchases & Cash Separation
- **Credit Sale**: Increases Sales Revenue and Customer Receivable (`+total_amount`). Cash and Bank balances remain unchanged (`₹0`).
- **Credit Purchase**: Increases Purchase Cost and Supplier Payable (`+total_amount`). Cash and Bank balances remain unchanged (`₹0`).
- **Payment Received**: Reduces Customer Receivable and increases Cash or Bank/UPI balance. Does **not** double-count Sales Revenue.
- **Payment Made**: Reduces Supplier Payable and decreases Cash or Bank/UPI balance. Does **not** double-count Purchase Cost.

## 3. Purchase-to-Sale FIFO Cost Allocation
- Every posted Purchase item creates a `PurchaseLot` with `initial_quantity` and `remaining_quantity`.
- When a Sale is posted, matching active lots (by `product_id` or normalized `item_name` + `unit`) are locked and consumed in **FIFO** order (`purchase_date ASC, created_at ASC`).
- A single sale line can consume multiple purchase lots, creating `CostAllocation` rows.
- If purchase lots are insufficient, `has_incomplete_cost = True` is flagged rather than inventing a cost.

## 4. Profit Definitions
- `Net Sales = Gross Sales − Sales Returns`
- `Net COGS = Sales COGS − Sales Return Reversed Cost`
- `Gross Profit = Net Sales − Net COGS`
- `Net Profit = Gross Profit − Operating Expenses`

## 5. Returns & Reversals
- Posted transactions cannot be deleted (`HTTP 405`).
- **Sales Returns** restore `PurchaseLot.remaining_quantity` by reversing the original `CostAllocation`s, reduce Net Sales, and either adjust the party's Khata balance or record a Cash/Bank refund.
- **Reversals** mark the transaction `reversed`, post counter cash entries, restore allocated lots, and log an immutable `AuditLog` entry.

## 6. Daily Khata Formulas
- `Closing Cash = Opening Cash (before date) + Cash In − Cash Out`
- `Closing Bank = Opening Bank (before date) + Bank In − Bank Out`

## 7. Return Settlement Validation
- Cash or Bank/UPI refunds (`cash_refund`, `bank_refund`) are **rejected (`HTTP 400`)** whenever the original invoice/bill still has an unpaid `outstanding_amount > 0`.
- When an invoice has an unpaid balance (e.g., `₹10,000` sale, `₹4,000` paid, `₹6,000` outstanding), a `₹2,000` return must use `adjust_balance`, reducing Net Sales to `₹8,000` and Receivable to `₹4,000` with `₹0` cash/bank movement.
- When an invoice is fully paid (`outstanding_amount = ₹0`) and `₹2,000` is returned, `cash_refund` or `bank_refund` reduces Cash/Bank by `₹2,000` and leaves the customer balance at `₹0.00`.

## 8. Controlled Incomplete-Cost Reconciliation & Profit Reporting
- Sales posted without sufficient purchase lots are marked `has_incomplete_cost = True` and `cost_status = "incomplete"`.
- **Verified Gross Profit** includes **only** sales with complete or reconciled cost (`has_incomplete_cost = False`).
- **Provisional Gross Profit** and **Incomplete-Cost Sales** are reported separately so uncosted sales are never presented as verified profit.
- Once purchase lots are entered later, `POST /api/v1/transactions/{id}/reconcile-cost` allocates only the unallocated quantity, updates `cost_status = "reconciled"`, prevents duplicate allocations, and records an `AuditLog` (`action = "reconcile_cost"`).
