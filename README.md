# IAm-Unemployed

Semantic resume-to-jobs matcher. Upload a PDF resume; a language model extracts a structured
profile, the profile is embedded as a vector, and it's matched against live job listings **by
meaning** (Postgres + pgvector) rather than keyword overlap. The Jobs API used are: RemoteOK, 
Adzuna and Ai Dev Jobs.

Built as a portfolio project to practice a production-style full-stack system end to end: an async
API, background workers, an LLM extraction step, vector search, JWT auth with email verification,
and a test suite. Not a startup, just the real moving parts done properly.

[![CI](https://github.com/reysl-04/IAm-Unemployed/actions/workflows/ci.yml/badge.svg)](https://github.com/reysl-04/IAm-Unemployed/actions/workflows/ci.yml) [![Netlify Status](https://api.netlify.com/api/v1/badges/7f80a7eb-b478-4e41-9335-feb87455b597/deploy-status)](https://app.netlify.com/projects/iamunemployed/deploys)

( Please note that in order to use this app, wait up to a minute for the backend to start running )

## What it does

- Register, verify your email, and log in. The access token is held in memory; the refresh token is
  an `httpOnly` cookie (rotated server-side), so no token is readable by JavaScript.
- Upload a resume PDF **straight to object storage** through a presigned URL.
- A background worker extracts the text, calls an LLM for a structured profile, embeds it, and
  matches it against active jobs by cosine similarity in pgvector.
- Browse ranked matches, revisit past uploads, and delete a single resume or your entire account
  (stored files included).

## Demo
<img width="894" height="739" alt="image" src="https://github.com/user-attachments/assets/6efb81e9-44fd-4013-ad2e-f06324491764" />
<img width="902" height="756" alt="image" src="https://github.com/user-attachments/assets/65defe2e-7448-4540-ba8e-d62fb9393fea" />


## Architecture

```mermaid
flowchart LR
  U["Browser (React SPA)"] -->|"JWT access + httpOnly refresh cookie"| API["FastAPI"]
  U -->|"presigned PUT (PDF bytes)"| R2[("Cloudflare R2")]
  API --> PG[("Postgres + pgvector")]
  API -->|"enqueue process_resume"| REDIS[("Redis / arq")]
  REDIS --> W["arq worker"]
  W -->|"download PDF"| R2
  W -->|"extract profile"| GROQ["Groq LLM"]
  W -->|"embed"| VOY["Voyage embeddings"]
  W -->|"save profile, embedding, matches"| PG
```

The slow, external work (PDF parsing, the LLM call, embeddings, matching) runs **off the request
path** in an arq worker, so the upload request returns immediately and the API stays responsive.
Full write-up of the flow and the design decisions: **[ARCHITECTURE.md](ARCHITECTURE.md)**.

## Tech stack

| Area | Choice | Why |
| --- | --- | --- |
| API | **FastAPI** (async) | Async end to end, typed, automatic OpenAPI docs |
| DB | **Postgres + pgvector** | Relational data *and* vector similarity in one store |
| ORM | **SQLAlchemy 2.0** async + **asyncpg** | Native async DB access |
| Jobs | **arq** on **Redis** | Simple async task queue for the slow processing pipeline |
| Storage | **Cloudflare R2** (S3 API, boto3) | Presigned direct-to-storage uploads, no bytes through the API |
| LLM | **Groq** | Fast structured profile extraction |
| Embeddings | **Voyage AI** | 1024-dim vectors for semantic matching |
| Auth | JWT + `pwdlib` (argon2) | Access token in memory, refresh token in an httpOnly cookie |
| Email | **Resend** | Verification emails, sent from the worker |
| Migrations | **Alembic** | Versioned schema changes |
| Frontend | **React + Vite + Tailwind** | SPA for auth, upload, and results |
| Tooling | **uv**, **Docker Compose**, **pytest** | Reproducible deps, one-command stack, test pyramid |

## Getting started

### Prerequisites

- Docker + Docker Compose
- [uv](https://docs.astral.sh/uv/) (for running migrations and tests on the host)
- Node 18+ (frontend)
- API keys: Cloudflare R2, Groq, Voyage AI, Resend, Adzuna

### 1. Configure the environment

Create a `.env` in the project root:

```dotenv
# Postgres (used by the db container)
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=iam_unemployed

# Connections (containers override these; these values are for host-side alembic/pytest)
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5433/iam_unemployed
REDIS_URL=redis://localhost:6380/0

# Auth
JWT_ACCESS_SECRET=change-me
JWT_REFRESH_SECRET=change-me-too
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7
# Production (cross-site over HTTPS): COOKIE_SECURE=true, COOKIE_SAMESITE=none
COOKIE_SECURE=false
COOKIE_SAMESITE=lax

# Cloudflare R2
R2_ACCOUNT_ID=...
R2_ACCESS_KEY_ID=...
R2_SECRET_ACCESS_KEY=...
R2_BUCKET_NAME=...
R2_ENDPOINT_URL=https://<account>.r2.cloudflarestorage.com
PRESIGNED_URL_EXPIRATION=3600

# AI
GROQ_API_KEY=...
VOYAGE_API_KEY=...

# Job sources
AI_DEV_JOBS_API_KEY=...
ADZUNA_APP_ID=...
ADZUNA_APP_KEY=...
ADZUNA_COUNTRIES=["gb","us"]

# Email + frontend
RESEND_API_KEY=...
EMAIL_FROM=onboarding@resend.dev
FRONTEND_URL=http://localhost:5173
CORS_ORIGINS=["http://localhost:5173"]
```

> List values (`ADZUNA_COUNTRIES`, `CORS_ORIGINS`) are parsed as JSON.

### 2. Start the stack

```bash
docker compose up -d --build
```

Brings up Postgres (pgvector), Redis, the API on `:8000`, and the arq worker. In development,
`docker-compose.override.yml` mounts your source and enables `--reload`, so API changes apply
without rebuilding (restart the worker after changing worker code).

### 3. Run migrations

```bash
docker compose exec api alembic upgrade head
```

### 4. Frontend

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173
```

## Testing

Requires the Postgres container to be running (the suite uses a dedicated `*_test` database).

```bash
uv run pytest
```

The suite climbs the test pyramid: **unit** (pure functions), **integration** (repositories against a
real test DB with pgvector), **worker** (`process_resume` with all externals mocked), and **API**
(endpoints via httpx with dependency overrides). External services (Groq, Voyage, R2, Redis) are
always mocked, so tests are free, fast, and offline.

## Project structure

```
app/
  core/          # config, database, security, storage (R2), embeddings, email, rate limiting, deps
  modules/
    auth/        # register, login, JWT + httpOnly refresh cookie, email verification
    users/       # profile, account deletion (+ storage-cleanup worker task)
    resumes/     # presigned upload, confirm, status, matches, delete
    jobs/        # ingestion adapters, listings, arq WorkerSettings
    matches/     # match storage + retrieval
  main.py        # FastAPI app: CORS, rate limiter, routers
alembic/         # database migrations
frontend/        # React + Vite + Tailwind SPA
tests/           # unit, integration, worker, api
```

## License

See [LICENSE](LICENSE).
