# Architecture

IAm-Unemployed matches resumes to jobs **by meaning**. This document explains how the system is put
together and how a resume flows through it. The *why* behind the major choices lives as decision
records in [docs/adr/](docs/adr/).

## Components

```mermaid
flowchart TB
  subgraph Client
    SPA["React SPA (Vite)"]
  end
  subgraph Backend
    API["FastAPI (async)"]
    W["arq worker"]
  end
  subgraph Data
    PG[("Postgres + pgvector")]
    REDIS[("Redis")]
  end
  subgraph External
    R2[("Cloudflare R2")]
    GROQ["Groq (LLM)"]
    VOY["Voyage (embeddings)"]
    RESEND["Resend (email)"]
    SRC["Job sources: Adzuna, RemoteOK, AIDevJobs"]
  end

  SPA -->|"REST: Bearer access token + refresh cookie"| API
  SPA -->|"presigned PUT (bytes)"| R2
  API --> PG
  API -->|"enqueue"| REDIS
  REDIS --> W
  W --> PG
  W --> R2
  W --> GROQ
  W --> VOY
  W --> RESEND
  W -->|"ingest (cron)"| SRC
```

- **React SPA** — auth, resume upload, results. Access token in memory; refresh token in an httpOnly cookie.
- **FastAPI** — the REST API. Owns auth, validation, enqueuing jobs, and reads/writes to Postgres. It is never in the file-byte path.
- **arq worker** — runs the slow pipeline and scheduled jobs, out of the request path.
- **Postgres + pgvector** — relational data *and* 1024-dim embedding vectors in one store.
- **Redis** — arq's task queue.
- **Cloudflare R2** — object storage for the PDFs (S3 API via boto3).
- **Groq / Voyage / Resend** — LLM extraction, embeddings, transactional email.

## The resume pipeline

The upload is deliberately split so the API answers fast while the heavy work runs in the worker.

```mermaid
sequenceDiagram
  autonumber
  participant B as Browser
  participant API as FastAPI
  participant R2 as R2
  participant Q as Redis/arq
  participant W as Worker
  participant G as Groq
  participant V as Voyage
  participant DB as Postgres

  B->>API: POST /resumes/upload-url (filename, size)
  API->>DB: create resume + extraction (pending)
  API-->>B: presigned PUT URL + resume_id
  B->>R2: PUT pdf bytes (direct)
  B->>API: POST /resumes/{id}/confirm
  API->>Q: enqueue process_resume(resume_id)
  API-->>B: 202 Accepted
  W->>R2: download pdf
  W->>G: extract structured profile (JSON)
  W->>V: embed profile -> vector(1024)
  W->>DB: save profile + embedding, status = done
  W->>DB: cosine match vs active jobs, save matches
  loop poll until done
    B->>API: GET /resumes/{id} (status)
  end
  B->>API: GET /resumes/{id}/matches
```

See [ADR-0002](docs/adr/0002-async-background-worker-with-arq.md) and
[ADR-0003](docs/adr/0003-presigned-direct-to-r2-uploads.md).

## Data model

```mermaid
erDiagram
  users ||--o{ resumes : owns
  resumes ||--|| resume_extraction : has
  resumes ||--o{ matches : has
  jobs ||--o{ matches : referenced_by
```

Every foreign key uses `ON DELETE CASCADE`, so deleting a `user` removes their `resumes`, and each
resume's `resume_extraction` and `matches`, in one statement. The resume embedding lives on
`resume_extraction.embedding` as `vector(1024)`; jobs carry their own embedding for matching.
See [ADR-0001](docs/adr/0001-postgres-pgvector-for-semantic-matching.md) and
[ADR-0005](docs/adr/0005-cascade-deletes-and-worker-storage-cleanup.md).

## Semantic matching

Resume profiles and job postings are embedded into **1024-dimensional vectors** (Voyage). Matching
ranks active jobs by **cosine similarity** to the resume vector using pgvector's `<=>` operator.
Cosine compares the *direction* of two vectors (their meaning), independent of text length — so
"built REST APIs in Python" matches "FastAPI backend engineer" despite sharing no keywords. At the
current scale an exact scan is fine; an HNSW/IVFFlat index can be added for speed as the job pool
grows. See [ADR-0001](docs/adr/0001-postgres-pgvector-for-semantic-matching.md).

## Authentication

- Passwords are hashed with argon2 (pwdlib).
- Registration sends a verification email (from the worker); login is blocked until verified.
- On login the API returns a short-lived **access token** (JWT) in the body and sets a long-lived
  **refresh token** as an `httpOnly`, `SameSite`, path=`/auth` cookie.
- The SPA keeps the access token **in memory** and sends it as `Authorization: Bearer`. On a 401 it
  silently calls `POST /auth/refresh` (the cookie rides along) for a new access token; it does the
  same on app load to restore the session.
- Refresh tokens are **rotated** on every refresh and validated against a server-side hash
  (`rt_hash`); logout clears the cookie and the hash.
- `httpOnly` defends the refresh token against **XSS** (JS can't read it); `SameSite` mitigates
  **CSRF**; Bearer-header access is inherently CSRF-safe. See
  [ADR-0004](docs/adr/0004-jwt-auth-with-httponly-refresh-cookie.md).

## Background jobs

The arq worker (`WorkerSettings`) runs:

| Task | Trigger | Purpose |
| --- | --- | --- |
| `process_resume` | on upload confirm | the pipeline above |
| `ingest_remoteok` / `ingest_adzuna` / `ingest_ai_dev_jobs` | cron (daily) | pull + upsert job listings |
| `backfill_job_embeddings` | cron (every 30 min) | embed jobs missing a vector |
| `send_verification_email` | on register / resend | Resend email |
| `delete_storage_objects` | on account deletion | batch-delete a user's R2 files |

## Storage and blocking I/O

R2 access uses the **synchronous** boto3 client. Since the API and worker are async, blocking boto3
calls are wrapped in `asyncio.to_thread` so they don't stall the event loop. Uploads go
**browser → R2** via presigned URLs; downloads (for processing) and deletes go through the backend.
See [ADR-0006](docs/adr/0006-blocking-io-with-to_thread-vs-arq.md).

## Cross-cutting

- **CORS** limited to configured origins, with credentials enabled for the refresh cookie.
- **Rate limiting** (slowapi) on register / login / resend (5/min).
- **Migrations** via Alembic.
- **Tests**: unit, repository integration (real test DB with pgvector), worker, and API — external
  services always mocked. See the [README](README.md).

## Decisions

The rationale (context, alternatives, consequences) for each major choice is recorded as an ADR in
[docs/adr/](docs/adr/).
