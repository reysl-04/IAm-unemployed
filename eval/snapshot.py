"""Freeze the job set the eval runs against.

Loads ONLY the `jobs` table out of a plain-SQL pg_dump (users, resumes, etc. in
the dump are never read) into a separate `jobs_eval` database, then deletes
jobs without an embedding so vector search and keyword search see exactly the
same candidate set.

Usage (from the repo root; the database is created if it doesn't exist):
    uv run python eval/snapshot.py --dump dump.sql

WARNING: drops and recreates the `jobs` table in the eval database.
"""

import argparse
import asyncio
import hashlib
import io
import json
from datetime import UTC, datetime

import asyncpg

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from common import SNAPSHOT_META_PATH, eval_database_url

from app.modules.jobs.models import Job  # noqa: E402


def read_jobs_copy_block(dump_path: str) -> tuple[list[str], bytes]:
    """Return the column list and the raw COPY data lines for public.jobs."""
    columns: list[str] | None = None
    buf = io.BytesIO()
    with open(dump_path, "rb") as f:
        for line in f:
            if columns is None:
                if line.startswith(b"COPY public.jobs ("):
                    inside = line.split(b"(", 1)[1].split(b")", 1)[0].decode()
                    columns = [c.strip() for c in inside.split(",")]
                continue
            if line == b"\\.\n":
                break
            buf.write(line)
    if columns is None:
        raise SystemExit(f"No 'COPY public.jobs' block found in {dump_path}")
    return columns, buf.getvalue()


def sha256_of(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


async def ensure_database(url: str) -> None:
    """CREATE DATABASE can't run inside a transaction, so use a bare asyncpg connection."""
    dsn = url.replace("postgresql+asyncpg://", "postgresql://")
    base, db_name = dsn.rsplit("/", 1)
    conn = await asyncpg.connect(base + "/postgres")
    try:
        exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", db_name)
        if not exists:
            await conn.execute(f'CREATE DATABASE "{db_name}"')
            print(f"Created database {db_name}")
    finally:
        await conn.close()


async def main(dump_path: str) -> None:
    url = eval_database_url()
    await ensure_database(url)
    columns, data = read_jobs_copy_block(dump_path)

    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(lambda sync_conn: Job.__table__.drop(sync_conn, checkfirst=True))
        await conn.run_sync(lambda sync_conn: Job.__table__.create(sync_conn))

        raw = (await conn.get_raw_connection()).driver_connection
        await raw.copy_to_table("jobs", source=io.BytesIO(data), columns=columns, format="text")

        loaded = (await conn.execute(text("SELECT count(*) FROM jobs"))).scalar_one()
        dropped = (await conn.execute(text("DELETE FROM jobs WHERE embedding IS NULL"))).rowcount
        by_source = (await conn.execute(text(
            "SELECT source, count(*) FROM jobs GROUP BY source ORDER BY source"
        ))).all()
        latest = (await conn.execute(text("SELECT max(last_seen_at) FROM jobs"))).scalar_one()
    await engine.dispose()

    meta = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "dump_file": dump_path,
        "dump_sha256": sha256_of(dump_path),
        "rows_in_dump": loaded,
        "dropped_without_embedding": dropped,
        "rows_kept": loaded - dropped,
        "kept_by_source": {source: n for source, n in by_source},
        "latest_last_seen_at": latest.isoformat() if latest else None,
    }
    SNAPSHOT_META_PATH.write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dump", default="dump.sql", help="plain-SQL pg_dump file")
    args = parser.parse_args()
    asyncio.run(main(args.dump))
