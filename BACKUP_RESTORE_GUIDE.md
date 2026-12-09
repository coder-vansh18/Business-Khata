# Business Khata — Backup & Recovery Guide (`BACKUP_RESTORE_GUIDE.md`)

## 1. Strategy Overview
- **Primary Database**: Neon PostgreSQL 16 (includes Neon point-in-time recovery).
- **Off-Provider Backups**: Daily `pg_dump` custom-format backups stored outside Neon (e.g., encrypted cloud drive / local encrypted external drive).
- **In-App Export**: Owners can download a portable JSON snapshot anytime from **Settings → Download Backup (JSON)** (`GET /api/v1/businesses/current/backup`).
- **Retention**: Keep 7 daily backups, 4 weekly backups, and 12 monthly backups.

## 2. Backup Command (`pg_dump`)
Run before any database migration and on a daily schedule:
```powershell
pg_dump "$env:DATABASE_URL" -Fc -f "khata_backup_$(Get-Date -Format 'yyyy-MM-dd').dump"
```
Optional encryption (using 7-Zip or GPG before uploading off-site):
```powershell
7z a -p -mhe=on "khata_backup_$(Get-Date -Format 'yyyy-MM-dd').dump.7z" "khata_backup_$(Get-Date -Format 'yyyy-MM-dd').dump"
```

## 3. Restore Procedure (`pg_restore`)
1. Stop writes (pause Render web service or switch to maintenance).
2. Create a clean target PostgreSQL 16 database (`createdb` or new Neon branch/database).
3. Restore the dump:
   ```powershell
   pg_restore --no-owner --no-acl -d "$env:RESTORE_DATABASE_URL" "khata_backup_YYYY-MM-DD.dump"
   ```
4. Verify restored data:
   - Check `/health`
   - Verify row counts in `contacts`, `transactions`, `payments`, `purchase_lots`, `cost_allocations`, `returns`
   - Verify Customer Receivables, Supplier Payables, Cash Balance, and Bank Balance in **Dashboard** and **Daily Khata**.

## 4. Verification Status
- **SQLite file backup & integrity check**: Verified during local audit.
- **PostgreSQL `pg_dump` / `pg_restore` execution**: **Not yet executed** (requires Neon PostgreSQL 16 connection string + `postgresql-client` tools).
