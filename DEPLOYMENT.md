# Charge Grid - Deployment Guide

This guide walks through deploying **Charge Grid** from scratch using your own accounts, credentials, and infrastructure.

> **Important:** The backend of this project uses **MongoDB** (Motor async driver). No PostgreSQL. The frontend lists the Gemini SDK (`@google/genai`) as a dependency but has **no code path that calls it**; there is no Tavily integration in the codebase. All credentials must be provided via environment variables. Never commit real `.env` files.

---

## 1. Prerequisites

- A GitHub account
- A Vercel account (frontend hosting)
- A backend hosting account: **Railway** or **Render** (FastAPI + WebSockets + background tasks)
- A managed MongoDB database: **MongoDB Atlas** (free M0 tier is fine for a demo)

Local tools: Git, Node.js 18+, Python 3.12+.

---

## 2. Database Setup (MongoDB Atlas)

1. Create a free **MongoDB Atlas** cluster at https://www.mongodb.com/atlas.
2. In **Database Access**, create a database user with a strong password (e.g. `chargegrid`).
3. In **Network Access**, add the IP addresses that will connect:
   - Backend host IP (Railway/Render), or `0.0.0.0/0` to allow all (fine for a demo, tighten for production).
   - Your local IP for development.
4. Choose your database name (e.g. `chargegrid`).
5. Copy the connection string from **Connect → Drivers**. It looks like:

```
mongodb+srv://USER:PASSWORD@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
```

`MONGO_URI` takes this string; `MONGO_DB_NAME` is the database name. Tables/collections and indexes are auto-created on startup by `init_db()` — nothing to pre-provision.

---

## 3. API Keys

### 3.1 Gemini API Key

1. Go to https://aistudio.google.com/apikey and create a key.
2. Store it only in backend/frontend hosting environment variables (see section 5).

> The `@google/genai` package is currently a dependency of the frontend. At the time of writing there is no code path that calls Gemini; this placeholder documents where the key belongs. **Do not embed the key in JS source or client bundles.**

---

## 4. Environment Variables

### Backend (`backend/backend/.env`)

```env
APP_NAME=Charge Grid
APP_ENV=production
DEBUG=false

MONGO_URI=mongodb+srv://USER:PASSWORD@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
MONGO_DB_NAME=chargegrid

SECRET_KEY=<generate with: openssl rand -hex 32>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60

ALLOCATOR_INTERVAL_SECONDS=60
SITE_POWER_CAP_KW=50

WS_HEARTBEAT_INTERVAL=30

# Keep the demo telemetry simulator running (set false for real telemetry only)
ENABLE_SIMULATOR=true
# Optional: defaults to true only when APP_ENV=development.
# In production, explicit seeding only runs against an empty database.
SEED_DEMO_DATA=false

# CORS: JSON array OR comma-separated list of allowed origins
CORS_ALLOWED_ORIGINS=["https://<your-frontend-domain>"]
# or, for a single origin:
# FRONTEND_URL=https://<your-frontend-domain>
# Optional regex (e.g. allow any Render-hosted frontend):
# CORS_ALLOW_ORIGIN_REGEX=https://[a-z0-9-]+\.onrender\.com
```

### Frontend (`frontend/.env`)

```env
VITE_API_BASE_URL=https://<your-backend-domain>/api/v1
# The /api/v1 suffix is optional; it is appended automatically when the URL has no path.
```

---

## 5. GitHub Setup

1. Create a new GitHub repository (private or public) named `ChargeGrid`.
2. From the project root:

```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/sk-sadik/ChargeGrid.git
git push -u origin main
```

3. Verify `.env` files are **never** tracked:

```bash
git ls-files | findstr /I ".env"
# Only .env.example files should appear
```

---

## 6. Backend & Full-Stack Deployment (Railway or Render)

### Option A — Render Blueprint (recommended, deploys both services)

The repository root contains a `render.yaml` that creates both services in one go:

| Service | Type | Root directory | Notes |
|---|---|---|---|
| `chargegrid-api` | Web Service (Docker) | `backend/backend` | FastAPI + WebSockets; readiness check `/ready` |
| `chargegrid-web` | Static Site | `frontend` | `npm ci && npm run build`, SPA rewrite to `/index.html` |

Steps:

1. Push the repo to GitHub.
2. In the Render Dashboard, choose **New + → Blueprint**, connect the repository, and apply `render.yaml`.
3. When prompted, enter **`MONGO_URI`** (your MongoDB Atlas connection string, e.g. `mongodb+srv://USER:PASSWORD@cluster0.xxxxx.mongodb.net`).
   - `SECRET_KEY` is generated automatically by Render and kept stable across deploys.
   - `APP_ENV=production`, `DEBUG=false`, and `SEED_DEMO_DATA=false` are preset.
   - `MONGO_DB_NAME=chargegrid` is preset.
4. Render builds and deploys both services:
   - The backend's `RENDER_EXTERNAL_URL` is injected into the frontend as `VITE_API_BASE_URL` at build time. The frontend appends `/api/v1` automatically.
   - The frontend's `RENDER_EXTERNAL_URL` is injected into the backend as `FRONTEND_URL` for CORS.
5. Open the frontend URL (`https://chargegrid-web.onrender.com`), register the first tenant, and use the dashboard.

Important notes:

- The backend's `free` plan spins down after inactivity. The first request wakes it (a few seconds); the allocator/simulator background loops resume after wake-up.
- Because `SEED_DEMO_DATA=false`, a fresh database has no demo users. Register from the frontend or call `POST /api/v1/auth/register`. If you want the demo dashboard populated, set `SEED_DEMO_DATA=true` — it only seeds an **empty** database and never wipes existing production data. It creates the well-known `site-a / demo123` login, so don't enable it on a public site.
- The backend no longer blocks its HTTP port on MongoDB startup; it begins listening immediately and retries the database connection in the background. Render uses `/ready` (which returns 503 until MongoDB is reachable and indexes exist) before routing traffic; `/health` is always available as a liveness probe and reports `db_ready`.
- If you rename the services, use custom domains, or want stricter CORS, set `FRONTEND_URL` (or `CORS_ALLOWED_ORIGINS`) on the backend and `VITE_API_BASE_URL` on the frontend explicitly, then redeploy the frontend (Vite embeds env vars at build time).

### Option B — Backend on Railway

1. Push the repo to GitHub, then create a **New Project → Deploy from GitHub repo**.
2. Set the **Root Directory** to `backend/backend`.
3. Add the backend environment variables from section 4 (production values, including `APP_ENV=production`).
4. Railway automatically uses the `Dockerfile`:

```bash
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
```

5. Add `APP_ENV=production` and a strong `SECRET_KEY`. The app refuses to boot with `APP_ENV=production` and the placeholder `SECRET_KEY`.

### Option C — Manual Render setup (without the Blueprint)

**Backend (Web Service):**

1. Create a **Web Service** from the GitHub repo.
2. Runtime: **Docker** (recommended — uses `backend/backend/Dockerfile`). Root directory: `backend/backend`.
   - Native Python alternative: build `pip install -r requirements.txt`, start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, and set `PYTHON_VERSION=3.12.7` (the pinned dependencies target Python 3.12).
3. Health check path: `/ready` (readiness — returns 503 until MongoDB is reachable). `/health` remains available as a liveness probe.
4. Add the backend environment variables from section 4. At minimum: `APP_ENV=production`, `DEBUG=false`, `SECRET_KEY`, `MONGO_URI`, `MONGO_DB_NAME`, and `FRONTEND_URL=https://<your-frontend-domain>` (or `CORS_ALLOWED_ORIGINS`).
5. Deploy.

**Frontend (Static Site):**

1. Create a **Static Site** from the same repo.
2. Root directory: `frontend`.
3. Build command: `npm ci && npm run build`.
4. Publish directory: `dist`.
5. Add the rewrite rule `/*` → `/index.html` (Rewrite, not Redirect) so client-side routes resolve.
6. Environment variable: `VITE_API_BASE_URL=https://<your-backend-domain>/api/v1` (or just `https://<your-backend-domain>` — `/api/v1` is appended when no path is present).
7. Deploy. Rebuild/redeploy whenever the backend URL changes (Vite embeds env vars at build time).

> WebSockets: Render web services support WebSocket connections. The frontend derives `wss://` automatically from an `https://` API URL.

---

## 7. Frontend Deployment (Vercel)

1. In Vercel, **Add New Project → Import** your GitHub repo `ChargeGrid`.
2. Set **Root Directory** to `frontend`.
3. Framework preset: **Vite** (auto-detected).
4. Build command: `npm run build` (default).
5. Output directory: `dist` (default).
6. Add the environment variable:

```env
VITE_API_BASE_URL=https://<your-backend-domain>/api/v1
```

7. Deploy. Rebuild/redeploy whenever the backend URL changes (Vite embeds env vars at build time).

---

## 8. CORS Configuration

On the backend, CORS is configured via environment variables. Allowed origins come from:

- `CORS_ALLOWED_ORIGINS` - either a JSON array (`["https://chargegrid.vercel.app","http://localhost:3000"]`) or a comma-separated list (`https://chargegrid.vercel.app,http://localhost:3000`). Trailing slashes are normalized.
- `FRONTEND_URL` - convenience single-origin setting that gets appended to the allowed list (this is what the Render Blueprint wires automatically).
- `CORS_ALLOW_ORIGIN_REGEX` - optional regex for matching origins, e.g. `https://[a-z0-9-]+\.onrender\.com`. Useful as a fallback for Render-hosted frontends.

Never use `allow_origins=["*"]` together with credentials. Local development already allows `http://localhost:3000`.

---

## 9. Production Testing

Backend:

```bash
curl -s https://<your-backend-domain>/health
curl -s https://<your-backend-domain>/ready
curl -s https://<your-backend-domain>/
```

`/health` returns `{"status":"healthy","db_ready":true,...}` once MongoDB is reachable. `/ready` returns 200 with `{"status":"ready","db_ready":true}` when the database is initialized and 503 with `{"status":"starting","db_ready":false}` while it is still connecting (for example, right after a deploy or free-tier wake-up). The server starts listening immediately and connects to MongoDB in the background.

Register the first tenant (production has no demo users):

```bash
curl -X POST https://<your-backend-domain>/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "your-site-id", "password": "<strong-password>"}'
```

Frontend:

1. Open your deployed frontend URL (Vercel or Render).
2. Register / sign in with your tenant account.
3. Confirm the live board connects (WS beacon shows connected).
4. Start/stop sessions, run the allocator, generate an invoice.
5. Open browser DevTools → Sources and confirm **no API keys** appear in the bundle.

---

## 10. Troubleshooting

| Symptom | Fix |
|---|---|
| Backend won't start: `SECRET_KEY is still the default placeholder` | Set a strong `SECRET_KEY` and `APP_ENV=production` |
| Render: `Port scan timeout reached` | The server now binds before MongoDB init; confirm the Dockerfile start command uses `${PORT}` and the service isn't crashing on import |
| `/ready` returns 503 / `/health` shows `db_ready: false` for a long time | Check Render logs for `MongoDB init attempt ... failed`; verify `MONGO_URI`, Atlas user password, and Atlas **Network Access** |
| CORS errors in browser | Check `CORS_ALLOWED_ORIGINS` / `FRONTEND_URL` / `CORS_ALLOW_ORIGIN_REGEX` matches the exact frontend origin (scheme + host, no path) |
| Frontend can't reach backend | Confirm `VITE_API_BASE_URL` points at the backend (with or without `/api/v1`) and redeploy the frontend after changing it |
| WebSocket disconnected | Host must support WebSockets; use `wss://` derived from an `https://` API URL |
| First request after idle is slow (Render free plan) | Free web services spin down after inactivity; the first request wakes the service |
| DB connection refused | Verify `MONGO_URI`, database user password, and that your backend IP is whitelisted in Atlas **Network Access** |
| `Server selection timeout` error | Atlas cluster is paused/not reachable from the backend host; check IP whitelist and cluster status |
| Backend slow or demo data reappears | Demo seeding only runs in development or when `SEED_DEMO_DATA=true`; keep `APP_ENV=production` and `SEED_DEMO_DATA=false` |

---

## 11. Security Notes

- Generate `SECRET_KEY` with `openssl rand -hex 32`. Never reuse the placeholder. The Render Blueprint uses `generateValue: true` to create it automatically.
- Rotate the key immediately if it was ever committed publicly.
- The demo login (`site-a` / `demo123`) only exists when demo seeding is enabled (development by default). Never enable it on a public production site.
- Keep `DEBUG=false` and `APP_ENV=production` in production.
- Keep the Atlas user password (and the whole `MONGO_URI`) out of source code; use environment variables/secrets manager on your hosting platform.
- Restrict Atlas **Network Access** to the backend host IP where possible instead of `0.0.0.0/0`.
- The frontend production build no longer pre-fills demo credentials in the login form.