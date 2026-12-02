# Deployment (free tiers)

This guide is a Phase 0 outline. Each step is completed and tested in Phase 7. Check the current free-tier terms of each service before you deploy (see [FREE_TIER_LIMITS.md](FREE_TIER_LIMITS.md)).

## Overview

| Part | Service | Free option |
|---|---|---|
| Frontend | Vercel | Hobby plan |
| Backend API and workers | Render, Koyeb, or Fly.io (choose one) | Free web service or small instance |
| Postgres + pgvector | Supabase (or Neon) | Free project |
| Redis | Upstash | Free database |
| Auth | Supabase Auth | Included |
| Errors | Sentry | Developer plan |
| LLM traces | Langfuse Cloud | Hobby plan |

## Step 1: Database (Supabase)

1. Create a Supabase project. Choose a region close to your backend.
2. In the SQL editor, enable the extension: `create extension if not exists vector;`
3. Copy the connection string (use the pooled connection for the backend) into `DATABASE_URL`.
4. Copy the project URL, anon key and JWT secret into the auth variables in `.env`.
5. Run migrations: `cd backend && uv run alembic upgrade head`.

**Keep-alive:** free projects pause after inactivity. Use a scheduled ping (GitHub Actions cron calling `/ready`) if you need it always on. Document the chosen approach in the README of your fork.

## Step 2: Redis (Upstash)

1. Create a Redis database in the region nearest to the backend.
2. Copy the `rediss://` URL into `REDIS_URL`.

## Step 3: Backend (pick one)

- **Render:** new Web Service from the repo, Docker runtime, root `backend/`. Set the health check path to `/health`. Free instances sleep when idle, so the first request can take tens of seconds.
- **Koyeb:** new Service from the Docker image. Set the port to 8000 and the health check to `/health`.
- **Fly.io:** `fly launch` in `backend/`. Check the current free allowance before you create the app.

Set every variable from `.env.example` in the host's secret store. Never bake secrets into the image.

## Step 4: Frontend (Vercel)

1. Import the repo, set the root directory to `frontend/`.
2. Set the `NEXT_PUBLIC_*` variables only. These are public by design; never place secrets there.
3. Deploy. Preview deployments are created for each PR.

## Step 5: GitHub Actions secrets

Add these in **GitHub → Settings → Secrets and variables → Actions**. The owner adds them personally; the repo never contains them.

| Secret | Used by |
|---|---|
| `VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` | Frontend deploy workflow |
| `RENDER_DEPLOY_HOOK_URL` (or the equivalent for Koyeb or Fly.io) | Backend deploy workflow |
| `DATABASE_URL` | Migration job (staging and production separately) |
| `SENTRY_AUTH_TOKEN` | Source map upload |
| `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` | Evals workflow (CI only, with low quotas) |

Use separate staging and production values. Rotate any key that is ever printed in a log.

## Step 6: Verify

- `GET <backend>/health` returns `200`.
- `GET <backend>/ready` returns `200` (database and Redis reachable).
- Open the frontend, sign in, send a message, and confirm the reply streams.
- In Langfuse, confirm a trace appears for the message.
- In Sentry, trigger a test error from a staging build and confirm it arrives.

## Rollback

Redeploy the previous image or Vercel deployment. Migrations are forward-only, so roll back code only when the schema change is backward compatible.
