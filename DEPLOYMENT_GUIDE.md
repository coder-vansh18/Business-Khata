# Business Khata — Cloud Deployment Guide (`DEPLOYMENT_GUIDE.md`)

**Target Architecture:** GitHub + Neon PostgreSQL 16 + Render (FastAPI) + Vercel (React PWA)

---

## Step 1: Push Safely to GitHub (Windows PowerShell)
Verify `.gitignore` is in place so `.venv/`, `node_modules/`, `.env`, and `*.db` are excluded:
```powershell
cd "c:\Users\user\Desktop\Buisness Khata"
git init
git status
git add .
git commit -m "Initial Business Khata production-ready commit"
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/business-khata.git
git push -u origin main
```

---

## Step 2: Create Neon PostgreSQL 16 Database
1. Sign in at **neon.tech** and create a new project (`business-khata`, **PostgreSQL 16**, region closest to India e.g. `ap-southeast-1` Singapore or `ap-south-1`).
2. Copy the **Connection String** (e.g. `postgresql://user:pass@ep-xxxx.neon.tech/neondb?sslmode=require`).
3. *(Optional but recommended)* Run Alembic migrations & the full PostgreSQL test suite from your laptop first:
   ```powershell
   cd "c:\Users\user\Desktop\Buisness Khata\backend"
   $env:DATABASE_URL="postgresql+psycopg://<NEON_USER>:<NEON_PASS>@<NEON_HOST>/neondb?sslmode=require"
   $env:TEST_DATABASE_URL=$env:DATABASE_URL
   .\.venv\Scripts\alembic.exe upgrade head
   .\.venv\Scripts\python.exe -m pytest tests -v
   ```

---

## Step 3: Deploy Backend on Render
1. Sign in at **render.com** → **New +** → **Web Service** (or **Blueprint** using `render.yaml`).
2. Connect your GitHub repository `business-khata`.
3. Configure:
   - **Root Directory**: `backend`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path**: `/health`
4. Add Environment Variables:
   - `ENVIRONMENT` = `production`
   - `DATABASE_URL` = `<Your Neon PostgreSQL connection string>`
   - `SECRET_KEY` = `<Generate 64-char random hex string>`
   - `CORS_ORIGINS` = `https://<your-vercel-app>.vercel.app` (update after Step 4)
   - `TIMEZONE` = `Asia/Kolkata`
5. Deploy and verify `https://<your-render-service>.onrender.com/health` returns `{"status":"ok","database":"postgresql",...}`.

---

## Step 4: Deploy Frontend PWA on Vercel
1. Sign in at **vercel.com** → **Add New Project** → Import `business-khata`.
2. Configure:
   - **Root Directory**: `frontend`
   - **Framework Preset**: `Vite`
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
3. Add Environment Variable:
   - `VITE_API_URL` = `https://<your-render-service>.onrender.com/api/v1`
4. Deploy. Copy your Vercel HTTPS URL (e.g. `https://business-khata.vercel.app`).
5. Go back to **Render → Environment** and set `CORS_ORIGINS` to `https://business-khata.vercel.app` (save & redeploy).
