"""Benchmark job ingestion (repository.upsert_jobs) on a real dataset.

Rebuilds the "fetched" jobs from whatever is already in the target database, so
no external API is called and every run sees identical input. Two scenarios:

  daily  - re-ingest the same jobs (the common case: most postings unchanged)
  cold   - ingest everything into an empty jobs table (first deploy)

Usage (from the repo root), against a disposable copy of the data:
    BENCH_DATABASE_URL="postgresql+asyncpg://USER:PASS@HOST:PORT/jobs_bench" \
        uv run python scripts/benchmark_ingest.py --runs 3

WARNING: the "cold" scenario TRUNCATEs the jobs table. Never point this at production.
"""

import argparse
import asyncio
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select, text  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402

from app.modules.jobs.models import Job  # noqa: E402
from app.modules.jobs.repository import upsert_jobs  # noqa: E402
from app.modules.jobs.schemas import NormalizedJob  # noqa: E402


async def load_input(Session) -> dict[str, list[NormalizedJob]]:
    """Turn the stored jobs back into what the source adapters would hand us."""
    by_source: dict[str, list[NormalizedJob]] = {}
    async with Session() as session:
        rows = (await session.scalars(select(Job).order_by(Job.id))).all()
        for job in rows:
            by_source.setdefault(job.source, []).append(
                NormalizedJob(
                    source=job.source,
                    external_id=job.external_id,
                    title=job.title,
                    company=job.company,
                    location=job.location,
                    description=job.description,
                    url=job.url,
                    salary_min=job.salary_min,
                    salary_max=job.salary_max,
                    source_updated_at=job.source_updated_at,
                    raw_payload=job.raw_payload,
                )
            )
    return by_source


async def ingest_all(Session, jobs_by_source) -> float:
    start = time.perf_counter()
    for source, jobs in jobs_by_source.items():
        async with Session() as session:
            await upsert_jobs(session, source, jobs)
    return time.perf_counter() - start


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--scenario", choices=["daily", "cold", "both"], default="both")
    args = parser.parse_args()

    url = os.environ.get("BENCH_DATABASE_URL")
    if not url:
        sys.exit("Set BENCH_DATABASE_URL to a disposable database (see docstring).")

    engine = create_async_engine(url)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    jobs_by_source = await load_input(Session)
    total = sum(len(j) for j in jobs_by_source.values())
    print(f"input: {total} jobs from {len(jobs_by_source)} sources")

    scenarios = ["daily", "cold"] if args.scenario == "both" else [args.scenario]
    for scenario in scenarios:
        times = []
        for _ in range(args.runs):
            if scenario == "cold":
                async with engine.begin() as conn:
                    await conn.execute(text("TRUNCATE jobs RESTART IDENTITY CASCADE"))
            times.append(await ingest_all(Session, jobs_by_source))
        print(
            f"{scenario:>5}: median {statistics.median(times):.2f}s "
            f"(runs: {', '.join(f'{t:.2f}' for t in times)})"
        )

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
