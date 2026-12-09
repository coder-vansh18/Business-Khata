# Business Khata — Production Deployment & PostgreSQL 16 Audit (`DEPLOYMENT_AUDIT.md`)

**Audit Date:** 2026-12-09  
**Target Cloud Stack:** Vercel (Frontend PWA) + Render (FastAPI Backend) + Neon PostgreSQL 16 (Database) + GitHub  

---

## 1. Existing Architecture Summary
- **Frontend**: React 18 + TypeScript + Vite 6 + Tailwind CSS + `vite-plugin-pwa` (Workbox) + Dexie.js IndexedDB + TanStack Query.
- **Backend**: Python 3.13 + FastAPI 0.115 + SQLAlchemy 2.0 + Alembic 1.14 + Pydantic 2 + `psycopg[binary]` 3.2.3 + `bcrypt` + `python-jose`.
- **Accounting Engine**: `Numeric(14, 2)` / `Numeric(14, 4)` decimal arithmetic, FIFO `PurchaseLot` & `CostAllocation`, immutable posted transactions with reversals and `AuditLog`, Cash/Bank separation, return settlement validation, and controlled incomplete-cost reconciliation.

---

## 2. Deployment Blockers Identified (Before Phase 2/3 Fixes)

| # | Severity | Component | Finding | Remediation |
| --- | --- | --- | --- | --- |
| 1 | **Critical** | Repository | Missing `.gitignore` risks committing `.venv/`, `node_modules/`, `business_khata.db`, and `.env` secrets to GitHub. | Add root `.gitignore`. |
| 2 | **Critical** | `config.py` | `DATABASE_URL` defaults to SQLite and `SECRET_KEY` defaults to a dev string even if `ENVIRONMENT=production`. | Enforce fail-fast validation in `production`: reject SQLite `DATABASE_URL` and default `SECRET_KEY`. |
| 3 | **High** | `config.py` / `alembic/env.py` | Neon/Render supply `postgres://` or `postgresql://` URLs, which fail without `+psycopg` for psycopg3. | Normalize `postgres://` and `postgresql://` to `postgresql+psycopg://`. |
| 4 | **High** | `database.py` | Missing `pool_recycle` / `pool_size` tuning for Neon serverless PostgreSQL idle connection drops. | Add `pool_size=5, max_overflow=10, pool_recycle=300` for PostgreSQL. |
| 5 | **High** | `main.py` | `Base.metadata.create_all` runs in `lifespan` even in production, bypassing Alembic migrations. | Run `create_all` only in `development`; add DB ping (`SELECT 1`) to `/health`. |
| 6 | **High** | `frontend/` | Missing `vercel.json` SPA rewrite causes `404` when refreshing React Router routes on Vercel. | Add `frontend/vercel.json` with SPA rewrite and SW cache headers. |
| 7 | **Medium** | `backend/` | No `render.yaml` or production `.env.production.example` for Render + Vercel. | Add `render.yaml`, `backend/.env.production.example`, and `frontend/.env.production.example`. |
| 8 | **External Blocker** | PostgreSQL 16 | Neither PostgreSQL nor Docker is installed locally; live PostgreSQL 16 migrations, `SELECT ... FOR UPDATE`, and `pg_dump`/`pg_restore` require a Neon PostgreSQL 16 connection string from the user. | Prepare `test_postgresql_concurrency.py` and pause for Neon `DATABASE_URL` to execute live verification. |
