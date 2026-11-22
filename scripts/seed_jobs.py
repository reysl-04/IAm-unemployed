"""One-off: fetch jobs from every source and embed them.

Runs the ingestion + embedding tasks directly (no worker/queue needed) against
whatever `DATABASE_URL` points at. Useful for seeding a fresh deploy, since the
arq cron won't fire while the free Render service is idle.

Usage (from the repo root):
    uv run python scripts/seed_jobs.py

To seed the PRODUCTION database from your machine, point DATABASE_URL at Neon
first (env var overrides the .env value):
    DATABASE_URL="postgresql+asyncpg://USER:PASS@HOST/DB?ssl=require" uv run python scripts/seed_jobs.py
"""

import asyncio
import os
import sys

# Make `app` importable no matter how this script is invoked.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import func, select  # noqa: E402

from app.core.database import AsyncSessionlocal  # noqa: E402
from app.modules.jobs.models import Job  # noqa: E402
from app.modules.jobs.tasks.tasks import (  # noqa: E402
    backfill_job_embeddings,
    ingest_adzuna,
    ingest_ai_dev_jobs,
    ingest_remoteok,
)


async def _counts() -> tuple[int, int]:
    """(active jobs, active jobs that already have an embedding)."""
    async with AsyncSessionlocal() as session:
        total = await session.scalar(
            select(func.count()).select_from(Job).where(Job.is_active.is_(True))
        )
        embedded = await session.scalar(
            select(func.count())
            .select_from(Job)
            .where(Job.is_active.is_(True), Job.embedding.is_not(None))
        )
    return total or 0, embedded or 0


async def main() -> None:
    # # The tasks take an arq `ctx` they don't actually use, so None is fine.
    # for name, task in [
    #     ("remoteok", ingest_remoteok),
    #     ("adzuna", ingest_adzuna),
    #     ("ai_dev_jobs", ingest_ai_dev_jobs),
    # ]:
    #     try:
    #         await task(None)
    #         print(f"ingested: {name}")
    #     except Exception as exc:  # keep going if one source's key is missing
    #         print(f"skipped {name}: {exc}")

    # Each call embeds up to 200 jobs that lack a vector. Loop until every active
    # job has one (capped so a persistent failure can't spin forever).
    for _ in range(50):
        total, embedded = await _counts()
        if embedded >= total:
            break
        await backfill_job_embeddings(None)

    total, embedded = await _counts()
    print(f"done: {embedded}/{total} active jobs embedded")


if __name__ == "__main__":
    asyncio.run(main())
