import hashlib
from datetime import datetime

from sqlalchemy import case, func, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.jobs.models import Job
from app.modules.jobs.schemas import NormalizedJob


async def get_active_job(session: AsyncSession, job_id: int) -> Job | None:
    job = await session.get(Job, job_id)
    if job is None or not job.is_active:
        return None
    return job


async def list_active_jobs(
    session: AsyncSession,
    *,
    limit: int,
    cursor: tuple[datetime, int] | None = None,
) -> list[Job]:
    stmt = select(Job).where(Job.is_active.is_(True))

    if cursor is not None:
        # Keyset: resume strictly after the last (last_seen_at, id) we returned.
        # The row-value compare matches the (last_seen_at DESC, id DESC) ordering.
        stmt = stmt.where(tuple_(Job.last_seen_at, Job.id) < cursor)

    stmt = stmt.order_by(Job.last_seen_at.desc(), Job.id.desc()).limit(limit)

    result = await session.execute(stmt)
    return list(result.scalars().all())


async def match_jobs_by_embedding(
    session: AsyncSession, embedding: list[float], limit: int
) -> list[tuple[Job, float]]:
    """Return the active jobs nearest to `embedding` by cosine distance, closest first."""
    distance = Job.embedding.cosine_distance(embedding).label("distance")
    stmt = (
        select(Job, distance)
        .where(Job.is_active.is_(True), Job.embedding.is_not(None))
        .order_by(distance)
        .limit(limit)
    )
    result = await session.execute(stmt)
    return [(row.Job, row.distance) for row in result]

def _content_hash(job:NormalizedJob) -> str:
    payload = "|".join(
        [
            job.title.strip().lower(),
            job.company.strip().lower(),
            (job.location or "").strip().lower(),
            (job.description or "").strip().lower(),
            str(job.salary_min or ""),
            str(job.salary_max or ""),
        ]
    )
    content_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return content_hash

# ~13 bind parameters per row; 500 rows stays far below Postgres's 32,767 limit.
UPSERT_BATCH_SIZE = 500


def _to_row(source: str, job: NormalizedJob) -> dict:
    return {
        "source": source,
        "external_id": job.external_id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "description": job.description,
        "url": job.url,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "raw_payload": job.raw_payload,
        "content_hash": _content_hash(job),
        "source_updated_at": job.source_updated_at,
        "is_active": True,
    }


async def upsert_jobs(session: AsyncSession, source: str, jobs: list[NormalizedJob]) -> None:
    """Sync one source's feed into `jobs` in a single transaction.

    Batched INSERT ... ON CONFLICT replaces the old SELECT + commit per job (N+1):
    ~9,000 round trips for 4.5k jobs become ~10 statements and one commit.
    """
    # An empty feed is more likely a source outage than "every job closed",
    # so don't deactivate anything.
    if not jobs:
        return

    # One statement can't upsert the same row twice; keep the last copy of a
    # duplicated external_id.
    rows = list({job.external_id: _to_row(source, job) for job in jobs}.values())

    for start in range(0, len(rows), UPSERT_BATCH_SIZE):
        stmt = pg_insert(Job).values(rows[start:start + UPSERT_BATCH_SIZE])
        new = stmt.excluded  # the row we tried to insert
        content_changed = Job.content_hash != new.content_hash
        stmt = stmt.on_conflict_do_update(
            constraint="uq_jobs_source_external_id",
            set_={
                "title": new.title,
                "company": new.company,
                "location": new.location,
                "description": new.description,
                "url": new.url,
                "salary_min": new.salary_min,
                "salary_max": new.salary_max,
                "raw_payload": new.raw_payload,
                "content_hash": new.content_hash,
                "source_updated_at": new.source_updated_at,
                "is_active": True,
                # Keep the vector unless the content changed; NULL queues a re-embed.
                "embedding": case((content_changed, None), else_=Job.embedding),
                "updated_at": case((content_changed, func.now()), else_=Job.updated_at),
                # Set explicitly: ORM `onupdate` never fires for ON CONFLICT updates.
                "last_seen_at": func.now(),
            },
        )
        await session.execute(stmt)

    # now() is fixed for the whole transaction, so every job in this feed has
    # last_seen_at == now(). Anything older wasn't in the feed: deactivate it.
    await session.execute(
        update(Job)
        .where(
            Job.source == source,
            Job.is_active.is_(True),
            Job.last_seen_at < func.now(),
        )
        .values(is_active=False)
    )
    await session.commit()