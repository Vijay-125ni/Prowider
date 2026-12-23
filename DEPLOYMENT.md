# Prowider — Production Deployment Guide

Prowider consists of three production components:
1. **Database:** MongoDB Atlas (M0+ cluster, replica set enabled by default for ACID transactions)
2. **Backend API:** FastAPI (`backend/Dockerfile`)
3. **Frontend App:** Next.js 15 (`frontend/Dockerfile` or Vercel)

---

## Option 1 — Vercel (Frontend) + Render / Railway (Backend) + MongoDB Atlas

### 1. MongoDB Atlas
1. Create a cluster on [MongoDB Atlas](https://www.mongodb.com/atlas).
2. Create a database user under **Security → Database Access**.
3. Under **Security → Network Access**, add your backend host's outbound IPs (or `0.0.0.0/0` if using dynamic PaaS IPs, paired with strong credentials).
4. Copy the `mongodb+srv://...` connection string.

### 2. Deploy Backend (Render / Railway / Fly.io / Cloud Run)
- **Root Directory:** `backend`
- **Build / Dockerfile:** `backend/Dockerfile` (or `pip install -r requirements.txt`)
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Required Environment Variables:**
  ```env
  ENVIRONMENT=production
  MONGODB_URI=mongodb+srv://<user>:<password>@<cluster>.mongodb.net/?retryWrites=true&w=majority
  MONGODB_DB_NAME=prowider

  # Set to your deployed frontend URL (no trailing slash)
  FRONTEND_ORIGIN=https://your-prowider-app.vercel.app
  CORS_ORIGINS=https://your-prowider-app.vercel.app

  # Generate strong random secrets (64+ chars)
  JWT_SECRET_KEY=<long-random-secret>
  WEBHOOK_SECRET=<long-random-hmac-secret>

  # IMPORTANT: Required when frontend & backend are on different HTTPS domains
  COOKIE_SECURE=true
  COOKIE_SAMESITE=none
  EXPOSE_RESET_TOKEN_IN_DEV=false

  # Initial Admin account (used by scripts/seed.py)
  ADMIN_FULL_NAME=Platform Administrator
  ADMIN_EMAIL=admin@yourdomain.com
  ADMIN_PHONE=9000000001
  ADMIN_PASSWORD=<strong-admin-password>
  ```
- **One-Time Database Bootstrap:** Run once from your deployment shell or locally against the production `MONGODB_URI`:
  ```bash
  python -m scripts.seed
  ```
- Verify health: `GET https://<your-backend-domain>/api/health` returns `"connected": true` and `"transactions_supported": true`.

### 3. Deploy Frontend (Vercel)
- **Root Directory:** `frontend`
- **Framework Preset:** Next.js
- **Environment Variable:**
  ```env
  NEXT_PUBLIC_API_URL=https://<your-backend-domain>
  ```
- Deploy! Then open `https://your-prowider-app.vercel.app/login`, sign in as Admin, and create your services under **Admin → Services**.

---

## Option 2 — Docker Compose (Single VPS / VM)

1. Ensure Docker & Docker Compose v2 are installed on your server.
2. Update `JWT_SECRET_KEY`, `WEBHOOK_SECRET`, and `NEXT_PUBLIC_API_URL` in `docker-compose.yml` for your domain.
3. Start the stack (MongoDB replica set `rs0` auto-initializes, seeds Admin & indexes, and starts FastAPI + Next.js):
   ```bash
   docker compose up -d --build
   ```

---

## Pre-Launch Security Checklist
- [ ] `JWT_SECRET_KEY` and `WEBHOOK_SECRET` replaced with unique random secrets
- [ ] `ENVIRONMENT=production` and `EXPOSE_RESET_TOKEN_IN_DEV=false`
- [ ] `COOKIE_SECURE=true` over HTTPS (`COOKIE_SAMESITE=none` if cross-domain, `lax` if same-domain)
- [ ] Strong `ADMIN_PASSWORD` set before running `python -m scripts.seed`
- [ ] `backend/.env` and `frontend/.env.local` excluded from Git (already in `.gitignore`)
