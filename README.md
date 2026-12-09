# Business Khata

A production-oriented, mobile-first Progressive Web Application (PWA) for wholesale & retail **artificial jewellery, semi-precious stones, and beads** trading businesses.

## Features
- **Bilingual UI**: Full English & Hindi (`हिन्दी`) support with persistent user preferences.
- **Indian Formatting**: INR (`₹`) with Indian numbering (`1,23,456.00`), `DD/MM/YYYY` dates, `Asia/Kolkata` timezone, and exact `Decimal` arithmetic.
- **FIFO Purchase-to-Sale Costing**: Tracks purchase lots and automatically allocates COGS & Gross Profit using FIFO, including partial lots and sales/purchase return reversals.
- **Cash & Bank/UPI Separation**: Credit sales/purchases never distort cash balances.
- **Digital Khata Ledgers**: Party-wise statements with opening/closing balances, date filters, Share, and PDF export.
- **Daily Khata & 12 Reports**: Daily cash/bank closing, P&L, product-wise profit, outstanding reports, plus PDF & Excel exports.
- **Offline-First PWA**: Installable on Android, iOS, Windows, and macOS with Dexie.js IndexedDB drafts and idempotent auto-sync.

## Quick Start

### 1. Database (PostgreSQL)
Using Docker:
```bash
docker compose up -d db
```
Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL` and `SECRET_KEY`.

### 2. Backend (FastAPI)
```bash
cd backend
.venv\Scripts\activate
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend (React + Vite PWA)
```bash
cd frontend
npm install
npm run dev
```

### 4. Running Tests
```bash
# Backend accounting & API tests
backend\.venv\Scripts\pytest.exe backend\tests -v

# Frontend unit tests & production PWA build
npm --prefix frontend test
npm --prefix frontend run build
```
