# 6. Blocking I/O with `to_thread`; out-of-band work with arq

- **Status:** Accepted
- **Date:** 2026-07

## Context

The R2 client (boto3) is **synchronous** — its calls block. The API and worker run on an async event
loop, so calling boto3 directly on the loop would stall the whole process. Separately, some work
should not happen in the request at all. These are two different problems that are easy to conflate.

## Decision

Use the right tool for each axis:

- **`asyncio.to_thread`** for blocking calls that must run **during** the current request/task and
  whose result is needed there (e.g. R2 delete). It runs the call on a thread pool so the event loop
  stays free, and the caller awaits the result. In-process, request-scoped, no durability.
- **arq** for work that should run **out of band** and be **durable and retryable** (e.g. the resume
  pipeline, batch storage cleanup). A separate worker process picks it up; the caller doesn't wait.

An arq task is itself an async coroutine, so it *still* uses `to_thread` internally to call blocking
boto3. The two compose: **arq decides where/when work runs; `to_thread` is how you call blocking
code from async.**

## Consequences

- The event loop never blocks on I/O, so throughput stays high.
- `to_thread` is for blocking **I/O** libraries. CPU-bound work is a poor fit (the GIL prevents true
  parallelism) and would want a process pool instead.
- Two clear rules of thumb: need the result now, in this request → `to_thread`; can defer it and it
  must survive/retry → arq.

## Alternatives considered

- **An async S3 client** (`aioboto3`): removes the need for `to_thread` on R2 calls, but adds a
  less-maintained dependency and a clunkier API for a handful of operations.
- **Calling boto3 inline** on the event loop: stalls the server
