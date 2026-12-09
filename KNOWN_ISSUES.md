# Business Khata — Known Issues & Limitations

## Critical
- None.

## High
- None.

## Medium
1. **`pg_dump` / `pg_restore` CLI Not Executed Locally**
   - **Detail**: All 13 Pytest tests (including `SELECT ... FOR UPDATE` concurrency) and Alembic migrations have now been executed and passed against Neon PostgreSQL. However, `pg_dump` and `pg_restore` client binaries are not installed on this Windows workstation.
   - **Impact**: Run one `pg_dump` + `pg_restore` verification from a machine with PostgreSQL client tools (or use Neon branching/restore) before production go-live.
2. **Browser Offline Toggle Not Executed in Headless Sandbox**
   - **Detail**: `context.setOffline()` is unsupported in the `webview_browser` tool, so end-to-end browser offline disconnect/reconnect was not simulated in the browser UI. Backend `/api/v1/sync/batch` idempotency and Dexie queue logic are implemented and backend-tested, but a manual DevTools Offline test on a target phone/browser is recommended before field rollout.

## Low
1. **Frontend Bundle Chunk Size Warning**
   - **Detail**: `vite build` reports `dist/assets/index-*.js` at ~820 kB (gzipped ~236 kB) due to `recharts` being bundled in the main chunk. Lazy-loading `ReportsPage` / `DashboardPage` charts can reduce initial load size.
2. **Default Unit Dropdown Labels**
   - **Detail**: Unit names (`Packets`, `Pieces`, `Grams`, etc.) and `Settings` backup/offline status labels remain in English even in Hindi mode to keep backend unit matching consistent.
3. **Passlib / `python-jose` / `reportlab` Deprecation Warnings**
   - **Detail**: Python 3.13 emits deprecation warnings for `datetime.utcnow()` inside `python-jose` and `ast.NameConstant` inside `reportlab`. Functionality is unaffected.
