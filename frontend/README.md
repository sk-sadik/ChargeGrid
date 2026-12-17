# Charge Grid - Frontend

React + Vite + TypeScript dashboard for the Charge Grid grid-aware multi-tenant EV fleet charging orchestration platform.

## Run Locally

**Prerequisites:** Node.js 18+

1. Install dependencies:

   ```bash
   npm install
   ```

2. Create the environment file:

   ```bash
   cp .env.example .env
   ```

   Set `VITE_API_BASE_URL` to point at the FastAPI backend:

   ```env
   VITE_API_BASE_URL=http://localhost:8000/api/v1
   ```

3. Run the app:

   ```bash
   npm run dev
   ```

The frontend will be available at `http://localhost:3000`.

## Production Build

```bash
npm run build
npm run preview
```

Build output is written to `dist/`.

## Environment Variables

| Variable | Purpose | Default |
|---|---|---|
| `VITE_API_BASE_URL` | Base URL of the FastAPI backend. The `/api/v1` prefix is appended automatically if the value has no path. | `http://localhost:8000/api/v1` |

Never commit secrets to the frontend bundle. Any keys used server-side must stay on the backend.

## Deploying to Render

The repository root contains a `render.yaml` that deploys this app as a static site alongside the backend. It sets `VITE_API_BASE_URL` from the backend service's `RENDER_EXTERNAL_URL` at build time and adds the SPA rewrite `/*` → `/index.html`.

For manual setup: Static Site, root directory `frontend`, build command `npm ci && npm run build`, publish directory `dist`, and environment variable `VITE_API_BASE_URL=https://<your-backend-domain>` (or with `/api/v1`). Rebuild after changing the variable.