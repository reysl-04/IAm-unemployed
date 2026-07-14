# 3. Presigned, direct-to-R2 uploads

- **Status:** Accepted
- **Date:** 2026-07

## Context

Users upload resume PDFs. Routing those bytes *through* the API means the server spends bandwidth,
memory, and an open connection on every upload, and pays egress/compute to be a middleman for data
it only needs to store.

## Decision

The backend issues a **short-lived presigned `PUT` URL** scoped to a single object key (with the
content type fixed to `application/pdf`, and the size validated before signing). The **browser
uploads the bytes directly to R2**. The API is never in the byte path at upload time; the worker
later **downloads** the object to process it.

## Consequences

- The API stays light and uploads scale with R2, not with the server.
- R2 credentials never reach the browser — the browser only gets a time-limited URL for one object.
- Clear split of trust: the backend owns **authorization** (who may upload, under what key, size,
  and type); R2 owns the **data transfer**.
- Requires an R2 bucket CORS policy that allows the browser `PUT`, and the backend must enforce
  constraints at sign time.

## Alternatives considered

- **Proxy the upload through FastAPI**: simpler client, but streams every byte through the server.
- **Public bucket / long-lived credentials in the client**: insecure.
