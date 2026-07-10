from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.jobs import repository as jobs_repository
from app.modules.jobs.schemas import JobOut
from app.modules.matches import repository as matches_repository
from app.modules.matches.schemas import JobMatch
from app.modules.resumes import repository as resumes_repository

STORED_MATCH_LIMIT = 50


async def generate_matches(
    db: AsyncSession, resume_id: int, embedding: list[float]
) -> None:
    """Called by the worker: rank jobs against the resume embedding and store a snapshot."""
    rows = await jobs_repository.match_jobs_by_embedding(
        db, embedding, STORED_MATCH_LIMIT
    )
    scored = [(job.id, float(1 - distance)) for job, distance in rows]
    await matches_repository.save_matches(db, resume_id, scored)


async def get_matches(
    db: AsyncSession, resume_id: int, requesting_user_id: int, limit: int = 20
) -> list[JobMatch]:
    """Read the stored match snapshot for a resume (does not recompute)."""
    resume = await resumes_repository.get_by_id(db, resume_id)
    if resume is None or resume.user_id != requesting_user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found"
        )

    extraction = resume.extraction
    if extraction is None or extraction.status != "done":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resume is not processed yet",
        )

    rows = await matches_repository.get_by_resume(db, resume_id, limit)
    return [
        JobMatch(job=JobOut.model_validate(job), score=score) for job, score in rows
    ]
