import hashlib
from datetime import datetime

from sqlalchemy import select, tuple_, update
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

def _apply_fields(row: Job, job: NormalizedJob, content_hash: str) -> None:
    row.title = job.title
    row.company = job.company
    row.location = job.location
    row.description = job.description
    row.url = job.url
    row.salary_min = job.salary_min
    row.salary_max = job.salary_max
    row.raw_payload = job.raw_payload
    row.content_hash = content_hash
    row.source_updated_at = job.source_updated_at
    row.is_active = True

# FIX: N + 1 DB problem
async def upsert_jobs(session: AsyncSession, source: str, jobs: list[NormalizedJob]) -> None:
    seen_external_ids: set[str] = set()

    for job in jobs:
        seen_external_ids.add(job.external_id)
        new_hash = _content_hash(job)

        existing = await session.scalar(
            select(Job).where(Job.source == source, Job.external_id == job.external_id)
        )
        if existing is None:
            row = Job(source=source, external_id=job.external_id)
            _apply_fields(row, job, new_hash)
            session.add(row) 

        elif existing.content_hash != new_hash:
            _apply_fields(existing, job, new_hash)
            existing.embedding = None
        else:
            existing.is_active = True

        await session.commit()

    if seen_external_ids:
        await session.execute(
            update(Job)
            .where(
                Job.source == source,
                Job.is_active.is_(True),
                Job.external_id.not_in(seen_external_ids),
            )
            .values(is_active=False)
        )
        await session.commit()