# 5. Cascade deletes + worker storage cleanup

- **Status:** Accepted
- **Date:** 2026-07

## Context

Deleting a resume or an account must remove both the **database rows** and the **files in R2**.
Postgres and object storage are separate systems with no shared transaction, so "delete everything"
has to be handled deliberately in each.

## Decision

- **Database:** rely on `ON DELETE CASCADE` foreign keys. The graph is
  `users → resumes → { resume_extraction, matches }`, so deleting a parent removes its children in a
  single statement — delete a user and their resumes, extractions, and matches all go with it.
- **Object storage:** the DB cascade does not touch R2, so files are cleaned explicitly.
  - *Delete one resume:* remove its single object inline (`delete_object`).
  - *Delete an account:* **capture every resume's storage key first**, then delete the user (the DB
    cascades), then enqueue an arq job (`delete_storage_objects`) to **batch-delete** the objects.

## Consequences

- The database stays referentially consistent automatically.
- Keys must be read **before** deleting the user — the cascade destroys the resume rows that hold
  them, so afterwards there's no record of what to delete in R2.
- Batch deletion respects R2's limit of 1000 keys per `DeleteObjects` request.
- Account file cleanup is **eventual** (handled by the worker, with retries), while the account
  itself is gone synchronously — so "delete" returns success the moment the user is really removed.

## Alternatives considered

- **Delete objects one-by-one in the request**: N network round-trips that block the response, and a
  transient R2 error would fail (or half-complete) the whole deletion.
- **Bucket lifecycle rules**: neither immediate nor precise enough for a user-triggered erasure.
