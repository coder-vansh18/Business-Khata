# Business Khata — Security Audit (`SECURITY_AUDIT.md`)

**Audit Date:** 2026-12-09  

| Control | Implementation | Status |
| --- | --- | --- |
| Password Hashing | `bcrypt` salted hashing (`backend/app/core/security.py`) | **Verified** |
| JWT Auth | HS256 signed tokens with `ACCESS_TOKEN_EXPIRE_MINUTES` expiration | **Verified** |
| Production Secret Guard | `Settings.validate_production_settings` blocks weak/default `SECRET_KEY` and SQLite in `ENVIRONMENT=production` | **Verified (Unit Test)** |
| Tenant Isolation | `get_business_context` scopes every query to `business_id`; cross-business `X-Business-Id` returns `HTTP 403` | **Verified** |
| SQL Injection Protection | SQLAlchemy 2.0 ORM parameterized queries throughout | **Verified** |
| CORS Configuration | `CORS_ORIGINS` parsed from env var; restrict to exact Vercel frontend URL in production | **Configured** |
| Immutability & Audit Trail | `DELETE /transactions/{id}` returns `HTTP 405`; reversals & cost reconciliations log to `audit_logs` | **Verified** |
| Secrets Hygiene | Root `.gitignore` excludes `.env`, `*.db`, `.venv/`, `node_modules/` | **Configured** |
| DB Transport Security | Neon PostgreSQL uses `?sslmode=require` | **Required in Prod** |
