# API Documentation — Business Khata (`/api/v1`)

All business-scoped endpoints require:
- `Authorization: Bearer <token>`
- `X-Business-Id: <business_uuid>` (optional; defaults to user's default business)

## Authentication & Businesses
- `POST /api/v1/auth/register` — Register owner + initial business + opening cash/bank.
- `POST /api/v1/auth/login` — Authenticate and receive JWT token.
- `GET /api/v1/auth/me` — Current user profile and business memberships.
- `PATCH /api/v1/auth/preferences` — Update `preferred_language` (`en`/`hi`) or `preferred_theme` (`light`/`dark`).
- `GET /api/v1/businesses` / `POST /api/v1/businesses` — Multi-business SaaS support.
- `PUT /api/v1/businesses/current/opening-balances` — Adjust opening cash/bank.
- `GET /api/v1/businesses/current/backup` — Download full JSON backup.

## Contacts & Ledgers
- `GET /api/v1/contacts?search=&role=` — List/search contacts (`customer`, `supplier`).
- `POST /api/v1/contacts` — Create contact with roles and opening receivable/payable.
- `PATCH /api/v1/contacts/{id}` — Update contact details.
- `GET /api/v1/contacts/{id}/ledger?start_date=&end_date=` — Chronological Khata statement.
- `GET /api/v1/contacts/{id}/ledger/pdf` — Download Khata statement as PDF.

## Products
- `GET /api/v1/products?search=` — List product catalogue.
- `POST /api/v1/products` — Create product.
- `PATCH /api/v1/products/{id}` — Update product.

## Transactions & Costing
- `GET /api/v1/transactions` — Filterable transaction list.
- `POST /api/v1/transactions/sales` — Post or draft Sale (executes FIFO cost allocation).
- `POST /api/v1/transactions/purchases` — Post or draft Purchase (creates `PurchaseLot`s).
- `POST /api/v1/transactions/payments/received` — Record customer payment.
- `POST /api/v1/transactions/payments/made` — Record supplier payment.
- `POST /api/v1/transactions/expenses` — Record operating expense.
- `POST /api/v1/transactions/returns` — Record Sales Return or Purchase Return.
- `POST /api/v1/transactions/{id}/post` — Post a saved draft.
- `POST /api/v1/transactions/{id}/reverse` — Reverse a posted transaction with audit reason.

## Dashboard, Daily Khata, Reports & Sync
- `GET /api/v1/dashboard` — Live KPIs, 7-day trends, top customers & products.
- `GET /api/v1/daily-khata?target_date=YYYY-MM-DD` — Daily cash/bank & activity summary.
- `GET /api/v1/reports?preset=this_month` — Comprehensive P&L, product profit, outstanding, cash flow.
- `GET /api/v1/reports/export/pdf` & `/excel` — Download PDF or Excel report.
- `POST /api/v1/sync/batch` — Idempotent batch sync for offline transactions.
