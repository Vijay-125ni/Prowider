# Prowider — Multi-Service Lead Generation & Distribution Platform

## About the Project

**Prowider** is a full-stack multi-role SaaS marketplace that connects **customers** who need home or professional services with **verified service providers** who offer them.

Instead of customers calling dozens of businesses or providers fighting over unverified leads, Prowider acts as an intelligent, database-driven intermediary:

1. **Customers** sign up, log in, and submit a service enquiry with their city and requirements.
2. **Duplicate protection** ensures the same phone number cannot submit the exact same service twice (while still allowing requests for different services).
3. **Automatic Lead Distribution** routes each valid enquiry atomically to eligible providers using database-configured rules:
   - **Mandatory providers** configured for a service are always included.
   - **Optional providers** are selected fairly via persistent round-robin rotation stored in MongoDB.
   - **Monthly lead quotas** are enforced per billing period inside MongoDB ACID transactions so a provider never exceeds their limit.
4. **Service Providers** receive leads in real time on their dashboard, track remaining monthly quota, and renew via webhook-verified subscriptions.
5. **Administrators** manage services, provider profiles, mandatory/optional service mappings, lead assignments, subscriptions, notification retries, and built-in concurrency & webhook testing tools.

---

## Key Features

- **Unified Dynamic Login (Email or Phone Number):** Users sign in at `/login` with either their email address or 10-digit phone number. FastAPI verifies credentials against MongoDB, detects the account's actual stored role (`customer`, `provider`, or `admin`), and redirects automatically to the right portal.
- **Database-Driven Services & Rules:** Services, provider-service mappings (`is_mandatory`, `is_active`, `priority`), quotas, and rotation cursors live in MongoDB — zero hardcoded mock services or providers.
- **ACID Concurrency Safety:** Multi-document MongoDB transactions with snapshot read concern, majority write concern, and write-conflict retry handling ensure 20+ simultaneous enquiries never cause partial allocations, duplicate assignments, or quota overages.
- **Real-Time Updates (SSE) & Notifications:** Authenticated, role-filtered Server-Sent Events (`GET /api/events/stream`) push live updates to dashboards, paired with persistent in-app notifications, browser Web Notifications API alerts, failure logs, and background retry workers.
- **HMAC-Verified Payment Webhooks:** `POST /api/subscribe`, `POST /api/webhook/payment-success`, and `POST /api/webhook/payment-failed` verify `X-Prowider-Signature` using HMAC-SHA256, enforce idempotency via `payment_events.event_id`, and reset provider quota exactly once per subscription period.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS |
| **Backend** | Python 3.12, FastAPI, Pydantic v2, PyMongo, Argon2id (`argon2-cffi`), PyJWT |
| **Database** | MongoDB Atlas (or self-hosted MongoDB Replica Set `rs0`) for ACID transactions |
| **Real-Time & Security** | Server-Sent Events (SSE), HttpOnly access/refresh cookies, MongoDB rate limiting, HMAC-SHA256 webhooks |

---

## Project Structure

```text
Prowinder/
├── backend/
│   ├── app/
│   │   ├── core/          # Config, MongoDB client/indexes/transactions, Argon2id/JWT/HMAC, rate limiter
│   │   ├── routers/       # public, auth, customer, provider, admin, notifications, events, payments, test_tools
│   │   ├── schemas/       # Pydantic request/response models
│   │   ├── services/      # allocation_engine, notification_service, payment_service, events, bootstrap
│   │   └── main.py        # FastAPI app, CORS, startup index check & notification retry worker
│   ├── scripts/
│   │   └── seed.py        # Bootstraps indexes, platform settings, and initial Admin user
│   └── tests/             # Pytest unit tests
├── frontend/
│   ├── app/               # Landing, /login, /register/*, /customer/*, /provider/*, /admin/*
│   ├── components/        # PortalShell, PublicNavbar, RoleLoginForm, StatusBadge, ProfileView
│   └── lib/               # API client (auto token refresh), AuthContext, RealtimeContext (SSE)
└── docker-compose.yml
```

---

## Database Collections

- `users` — Customer, provider, and admin accounts (unique `email`, indexed `phone_number`)
- `provider_profiles` — Provider business details, city, approval status, active flag
- `services` — Service categories created by administrators and fetched dynamically by the frontend
- `provider_services` — Provider-to-service mappings (`is_mandatory`, `is_active`, `priority`)
- `enquiries` — Customer requests (compound unique index on `mobile_normalized + service_id`)
- `lead_assignments` — Individual provider lead allocations (unique `enquiry_id + provider_id`)
- `allocation_rotations` — Persistent per-service rotation state
- `provider_quotas` — Period-specific (`YYYY-MM`) quota usage and limits
- `subscriptions`, `payments`, `payment_events` — Billing records and idempotent webhook event log
- `user_sessions`, `password_reset_tokens`, `rate_limits` — Auth sessions and security controls with TTL indexes
- `notifications`, `notification_logs`, `platform_settings` — Persistent notifications and delivery audit trail

---

## Local Setup Guide

### 1. Prerequisites
- **Node.js 20+** and `npm`
- **Python 3.11 / 3.12**
- **MongoDB Atlas** (free M0 cluster — replica set enabled by default) **or** local MongoDB running with `--replSet rs0`

### 2. Configure & Bootstrap Backend

```powershell
cd backend
copy .env.example .env
# Edit backend/.env:
#   MONGODB_URI=<your MongoDB Atlas or replica-set URI>
#   JWT_SECRET_KEY=<long random secret>
#   WEBHOOK_SECRET=<long random secret>

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Initialize indexes, platform settings, and the Admin account (no mock data)
python -m scripts.seed

# Start FastAPI
uvicorn app.main:app --reload --port 8000
```

Verify `http://localhost:8000/api/health` returns `"connected": true` and `"transactions_supported": true`.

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

## First-Time Usage Flow

1. **Create Services in the Database:**
   - Open `http://localhost:3000/login` and sign in with your Administrator credentials from `backend/.env` (`ADMIN_EMAIL` / `ADMIN_PASSWORD`).
   - Go to **Admin → Services** (`/admin/services`) and create your service categories. They immediately appear on the public landing page, provider signup, and customer request form.
2. **Onboard Providers:**
   - Providers register at `/register/provider`, select the services they offer, and can be approved/activated by the Administrator under **Admin → Providers** (`/admin/providers`).
3. **Submit & Distribute Enquiries:**
   - Customers register at `/register/customer` and submit requests at `/customer/request-service`.
   - Eligible active providers receive leads in real time under `/provider/leads`.

---

## Running Tests

```powershell
cd backend
pytest -v
```

```powershell
cd frontend
npx tsc --noEmit
npm run build
```
