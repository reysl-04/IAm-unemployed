# 2. Async background worker with arq

- **Status:** Accepted
- **Date:** 2026-07

## Context

Processing a resume means: download the PDF, extract text, call an LLM (Groq) for a structured
profile, embed it (Voyage), and match it against jobs (pgvector). That takes seconds and depends on
external services that can be slow or fail. FastAPI runs on a single-threaded event loop, so doing
this work inside the request handler would stall the loop (starving other requests) and hold the
client's HTTP connection open long enough to time out with no way to retry a transient failure.

## Decision

After the upload is confirmed, enqueue **`process_resume`** to **arq** (a Redis-backed async task
queue). The API returns **`202 Accepted`** immediately and the SPA polls the resume's status. A
separate **worker process** runs the pipeline out of band. The same worker also hosts scheduled jobs
(job-source ingestion, embedding backfill), verification emails, and post-deletion storage cleanup.

## Consequences

- The API stays responsive; uploads feel instant.
- Transient failures (LLM/embedding hiccups) can be retried by the worker.
- Workers scale horizontally, independent of the API.
- Adds Redis and a worker process to operate, and introduces eventual consistency (the client polls
  for "done").

## Alternatives considered

- **Synchronous processing** in the request: blocks the event loop and times out; unacceptable.
- **FastAPI `BackgroundTasks`**: runs in the API process, dies with it, and offers no durability or
  retries — fine for fire-and-forget email, not for a multi-step external pipeline.
- **Celery**: Most established Python task queue, but it is not asyncio-native. The worker model is thread-based, so wiring into an async app is awkward and carries heavier setup. 