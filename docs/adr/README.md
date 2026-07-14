# Architecture Decision Records

Each file records one significant decision: the **context** it was made in, the **decision** itself,
its **consequences**, and the **alternatives** considered. Records are immutable. If a decision
changes, add a new record that supersedes the old one rather than editing history.

For the current system overview, see [ARCHITECTURE.md](../../ARCHITECTURE.md).

| # | Decision |
| --- | --- |
| [0001](0001-postgres-pgvector-for-semantic-matching.md) | Postgres + pgvector for semantic matching |
| [0002](0002-async-background-worker-with-arq.md) | Async background worker with arq |
| [0003](0003-presigned-direct-to-r2-uploads.md) | Presigned, direct-to-R2 uploads |
| [0004](0004-jwt-auth-with-httponly-refresh-cookie.md) | JWT auth: in-memory access token + httpOnly refresh cookie |
| [0005](0005-cascade-deletes-and-worker-storage-cleanup.md) | Cascade deletes + worker storage cleanup |
| [0006](0006-blocking-io-with-to_thread-vs-arq.md) | Blocking I/O with `to_thread`; out-of-band work with arq |
