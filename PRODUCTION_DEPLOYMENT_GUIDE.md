# Business Khata — Production Deployment & Recovery Guide

## 1. Prerequisites
- Docker & Docker Compose (or PostgreSQL 16 + Python 3.12+ + Node.js 20+)
- HTTPS reverse proxy (Nginx / Caddy / Cloudflare) — **required** for PWA installation and Service Worker registration on mobile devices.

## 2. Environment Configuration
1. Copy `backend/.env.example` to `backend/.env`:
   - `ENVIRONMENT=production`
   - `SECRET_KEY`: Generate a strong random 64-char hex string.
   - `DATABASE_URL`: `postgresql+psycopg://khata_user:<strong_password>@db:5432/business_khata`
   - `CORS_ORIGINS`: Set to your exact production frontend domain (e.g., `["https://khata.yourdomain.com"]`).

## 3. Database Migration & Startup
```bash
docker compose up -d db
cd backend
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
```

## 4. Frontend Production Build
```bash
cd frontend
npm ci
npm run build
```
Serve `frontend/dist/` via Nginx/Caddy and proxy `/api/` to `http://127.0.0.1:8000`.

## 5. Backup & Disaster Recovery Procedure
### Automated Daily PostgreSQL Backup
Run daily via cron / Windows Task Scheduler:
```bash
pg_dump -U khata_user -Fc business_khata > backup_$(date +%F).dump
```
### JSON Business Export
Owners can also download a portable JSON snapshot anytime from **Settings → Download Backup (JSON)** (`GET /api/v1/businesses/current/backup`).

### Restore Procedure
1. Stop the backend API service to prevent writes during restore.
2. Restore the PostgreSQL dump into a clean database:
   ```bash
   createdb -U khata_user business_khata_restored
   pg_restore -U khata_user -d business_khata_restored backup_YYYY-MM-DD.dump
   ```
3. Point `DATABASE_URL` to the restored database (or rename it), run `alembic upgrade head`, and restart the backend.
4. Verify `/health` and spot-check Cash/Bank balances in **Daily Khata**.

## 6. Pre-Go-Live PostgreSQL Verification Checklist
Because the development workstation did not have Docker or PostgreSQL installed, run these commands on your PostgreSQL 16 server before go-live:
```powershell
# 1. Start PostgreSQL 16 via Docker Compose
docker compose up -d db

# 2. Run Alembic migrations against PostgreSQL
cd backend
$env:DATABASE_URL="postgresql+psycopg://khata_user:khata_pass@localhost:5432/business_khata"
.\.venv\Scripts\alembic.exe upgrade head

# 3. Run the full accounting & concurrency test suite against PostgreSQL
$env:TEST_DATABASE_URL="postgresql+psycopg://khata_user:khata_pass@localhost:5432/business_khata"
.\.venv\Scripts\python.exe -m pytest tests -v
```
