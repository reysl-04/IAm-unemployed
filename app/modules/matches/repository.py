from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.jobs.models import Job
from app.modules.matches.models import Match


async def save_matches(
    db: AsyncSession, resume_id: int, scored_job_ids: list[tuple[int, float]]
) -> None:
    """Replace this resume's stored matches with a fresh snapshot (idempotent)."""
    await db.execute(delete(Match).where(Match.resume_id == resume_id))
    db.add_all(
        Match(resume_id=resume_id, job_id=job_id, score=score)
        for job_id, score in scored_job_ids
    )
    await db.commit()


async def get_by_resume(
    db: AsyncSession, resume_id: int, limit: int
) -> list[tuple[Job, float]]:
    """Read a resume's stored matches, joined to job details, best score first."""
    stmt = (
        select(Job, Match.score)
        .join(Match, Match.job_id == Job.id)
        .where(Match.resume_id == resume_id)
        .order_by(Match.score.desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    return [(row.Job, row.score) for row in result]
