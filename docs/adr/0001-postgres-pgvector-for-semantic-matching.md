# 1. Postgres + pgvector for semantic matching

- **Status:** Accepted
- **Date:** 2026-07

## Context

The core feature is matching a resume to jobs by *meaning*, not shared keywords. That needs two
things: ordinary relational data (users, resumes, jobs, matches) and **vector similarity search**
over embeddings. An embedding is a high-dimensional vector (1024 numbers here, using Voyage-4 model) that
encodes the meaning of text so that similar meanings sit close together.

## Decision

Use **Postgres with the `pgvector` extension**. Store embeddings in a `vector(1024)` column and rank
candidates by **cosine similarity** using the `<=>` operator. Cosine compares the direction of two
vectors and ignores their length, which is what we want for semantic closeness regardless of how
long the resume or posting is.

## Consequences

- One datastore for both relational data and vectors — no separate vector service to run or pay for.
- Standard SQL, transactions, and Alembic migrations apply to the vector data too.
- At the current job-pool size an exact scan is fast enough. As the pool grows, add an approximate
  index (HNSW or IVFFlat) for speed — a separate concern from the distance metric.

## Alternatives considered

- **Dedicated vector DB** (Pinecone, Weaviate, Qdrant): more infrastructure and another moving part
  for a project whose data comfortably fits in Postgres.
- **Keyword / full-text search** (Postgres `tsvector`): misses semantic matches(e.g. "built REST
  APIs in Python" would not match "FastAPI backend engineer" despite being the same role)