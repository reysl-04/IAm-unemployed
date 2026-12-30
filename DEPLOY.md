# Deploying (free tier)

How the live demo is hosted, and the free-tier limits that shape it. Every service below
has a free plan; limits were checked in December 2026 and change often, so re-check them.

```
Netlify (React SPA) ──HTTPS──> Render web service ──> Neon Postgres (pgvector)
                                 │ uvicorn + arq        Redis (arq queue + cron)
                                 │ in ONE container     Cloudflare R2 (PDFs)
                                 └─> Groq, Voyage, job APIs, email provider
UptimeRobot ──HEAD /health every few min──> Render (keeps it awake)
```

## 1. Database: Neon

1. Create a project and copy the **direct (non-pooled)** connection string.
2. Change the scheme to the async driver: `postgresql+asyncpg://USER:PASS@HOST/DB?ssl=require`.
3. No manual pgvector step is needed: the first migration runs
   `CREATE EXTENSION IF NOT EXISTS vector`. If it fails with a permissions error, run that
   statement once in Neon's SQL editor.

**Limits that matter:** 1 GB storage per project (writes that grow storage fail past it),
100 CU-hours of compute per month, and the compute scales to zero after 5 minutes idle.
Benchmark branches count against storage, so delete them when done.

## 2. Redis

Any hosted Redis works (`redis://` or `rediss://` for TLS). arq polls Redis about every
0.5 s while the worker is awake, which adds up to millions of commands a month. Avoid
free plans with a monthly command cap.

## 3. Storage: Cloudflare R2

Create a bucket and an API token with read/write on it. Set `R2_*` from the token page.
The browser uploads straight to R2 with a presigned PUT, so the bucket needs a CORS rule
allowing `PUT` from the Netlify origin with the `Content-Type` header.

## 4. API + worker: Render

`render.yaml` is a Blueprint: **New → Blueprint** and point it at this repo.

- One free web service runs **both** uvicorn and the arq worker via `honcho` and the
  `Procfile`, because Render's background-worker instances aren't free. On boot it runs
  `alembic upgrade head` first.
- Set every `sync: false` variable in the `iam-unemployed-env` group (see the comments in
  `render.yaml`). The frontend and API are on different sites, so production needs
  `COOKIE_SECURE=true` and `COOKIE_SAMESITE=none` (already set there) for the refresh
  cookie to be sent.
- `FRONTEND_URL` and `CORS_ORIGINS` must be the exact Netlify URL (no trailing slash).

**Free-tier constraints:**

- The service sleeps after ~15 minutes without traffic, and a sleeping worker misses its
  arq cron jobs (daily job ingestion, embedding backfill). Step 6 keeps it awake.
- **Outbound SMTP (ports 25, 465, 587) is blocked on free web services** (Render changelog,
  Sept 2025). Email has to go through a provider's HTTPS API, not SMTP.
- One service running 24/7 uses ~744 of the 750 free instance-hours a month, so there is
  no room for a second always-on free service on the same account.

## 5. Frontend: Netlify

`netlify.toml` builds `frontend/` and rewrites every path to `index.html`, so React Router
handles deep links like `/verify?token=...`. Set the build environment variable
`VITE_API_URL` to the Render URL. It is read at **build** time, so redeploy after
changing it.

## 6. Keep-alive: UptimeRobot

Add an HTTP monitor on `https://<render-url>/health` using the **HEAD** method, every
5 minutes. `/health` deliberately doesn't touch the database, so these pings keep Render
awake without waking Neon's compute.

## 7. Email

Verification emails are sent by the worker. Note: Resend's `onboarding@resend.dev` test
sender only delivers to the Resend account owner's own address, so real sign-ups need a
verified sending domain (or another HTTPS-API provider).
