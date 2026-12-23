# Prowider — Multi-Service Lead Distribution Marketplace

Prowider is a multi-role SaaS marketplace built with **Next.js (React + TypeScript + Tailwind CSS)**, **FastAPI (Python + PyMongo + Pydantic)**, and **MongoDB Replica Set / Atlas** (for ACID multi-document transactions).

---

## Architecture Overview

- **Entry Flow:** `/` (Landing Page) → `/select-role` → `/login/{customer|provider|admin}` → Role Dashboard
- **Authentication:** MongoDB-backed users, Argon2id password hashing, short-lived JWT access tokens + rotating opaque refresh tokens in `user_sessions` (HttpOnly cookies), MongoDB-backed auth rate limiting, and expiring `password_reset_tokens`.
- **RBAC:** Enforced on **both** FastAPI backend dependencies (`require_customer`, `require_provider`, `require_admin`) and Next.js portal guards. Frontend-supplied roles are never trusted.
- **Lead Distribution Engine (`backend/app/services/allocation_engine.py`):**
  - 100% database-driven via `services`, `provider_services`, `provider_profiles`, `provider_quotas`, and `allocation_rotations`.
  - Uses **MongoDB ACID transactions** with snapshot read concern, majority write concern, and write-conflict retries to support 20+ simultaneous submissions without partial allocations, duplicate assignments, or quota overages.
  - Initial seeded mapping:
    - **Service 1:** P1 mandatory + 2 rotating from {P2, P3, P4}
    - **Service 2:** P5 mandatory + 2 rotating from {P6, P7, P8}
    - **Service 3:** P1 & P4 mandatory + 1 rotating from {P2, P3, P5, P6, P7, P8}
- **Real-Time & Notifications:** Authenticated, role-filtered **Server-Sent Events (`GET /api/events/stream`)** + persistent `notifications` / `notification_logs` + independent background retry worker + browser Web Notifications API toggle.
- **Payments & Webhooks:** `POST /api/subscribe`, `POST /api/webhook/payment-success`, `POST /api/webhook/payment-failed` with **HMAC-SHA256 signature verification**, unique `payment_events.event_id` idempotency, and **exact-once quota reset** per subscription period.

---

## Option A — Quickest Setup (Docker Compose)

Docker starts a single-node MongoDB 7 replica set (`rs0`), runs the idempotent seed script, and launches FastAPI (`:8000`) and Next.js (`:3000`):

```bash
docker compose up --build
```

Then open **http://localhost:3000**.

---

## Option B — Manual Local Setup (Windows / macOS / Linux)

### 1. Prerequisites
- **Node.js** 20+ (and `npm`)
- **Python** 3.11 or 3.12 (ensure `python` is installed from python.org, **not** the Microsoft Store stub)
- **MongoDB Atlas** (recommended free M0 cluster — replica set is enabled by default!) **OR** local MongoDB started with `--replSet rs0`.

### 2. Configure & Start Backend

```powershell
cd backend
copy .env.example .env
# Edit .env: set MONGODB_URI to your MongoDB Atlas SRV URI or local replica set URI
# Change JWT_SECRET_KEY and WEBHOOK_SECRET to long random strings!

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Seed initial indexes, Admin, 3 Services, 8 Providers (P1-P8), and Demo Customer
python -m scripts.seed

# Start FastAPI
uvicorn app.main:app --reload --port 8000
```

API health check: `http://localhost:8000/api/health` (verify `"transactions_supported": true`).
Interactive API docs: `http://localhost:8000/docs`.

### 3. Configure & Start Frontend

```powershell
cd frontend
copy .env.local.example .env.local
# Confirm NEXT_PUBLIC_API_URL=http://localhost:8000

npm install
npm run dev
```

Open **http://localhost:3000**.

---

## Initial Seeded Login Credentials

Change these immediately in any shared or production environment (configurable via `backend/.env`):

| Role | Portal Route | Email | Default Password |
|---|---|---|---|
| **Administrator** | `/login/admin` | `admin@prowider.local` | `Admin@Prowider2026!` |
| **Customer (Demo)** | `/login/customer` | `customer@prowider.local` | `Customer@Prowider2026!` |
| **Providers (P1–P8)** | `/login/provider` | `provider1@prowider.local` … `provider8@prowider.local` | `Provider@Prowider2026!` |

---

## Verifying Core Features

1. **Duplicate prevention:** Submit an enquiry in `/customer/request-service` for Service 1 with mobile `9876543210`. Submit Service 2 with the same mobile (succeeds). Submit Service 1 again with the same mobile (rejected with `409 Conflict` by compound unique index).
2. **Concurrency & rotation:** Sign in as Admin → `/admin/test-tools`. Fire **10** or **20 simultaneous enquiries** on Service 1. Verify P1 hits at most **10/10** (zero overage!), extra enquiries stay **pending** cleanly, and optional providers (P2, P3, P4) rotate fairly.
3. **HMAC Webhooks & idempotency:** In `/admin/test-tools`, click **Simulate Success**, then **Trigger Duplicate Webhook** (returns `already_processed`, does NOT reset quota twice!), then **Test Invalid Signature** (rejected with `401`).
4. **Notification failure resilience:** Enable **Simulate Notif Failure**, fire an enquiry, confirm allocation still **commits** cleanly while notification logs show `failed`, then disable failure simulation and click **Retry Failed Notifications**.
5. **Unit tests:**
   ```powershell
   cd backend
   pytest
   ```
