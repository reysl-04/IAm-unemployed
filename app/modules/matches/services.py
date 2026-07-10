from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.jobs import repository as jobs_repository
from app.modules.jobs.schemas import JobOut
from app.modules.matches.schemas import JobMatch
from app.modules.resumes import repository as resumes_repository


async def get_matches(
    db: AsyncSession, resume_id: int, requesting_user_id: int, limit: int = 20
) -> list[JobMatch]:
    """Compute-on-read: rank active jobs by cosine similarity to the resume embedding."""
    resume = await resumes_repository.get_by_id(db, resume_id)
    if resume is None or resume.user_id != requesting_user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found"
        )

    extraction = resume.extraction
    if extraction is None or extraction.embedding is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resume is not processed yet",
        )

    rows = await jobs_repository.match_jobs_by_embedding(db, extraction.embedding, limit)
    return [
        JobMatch(job=JobOut.model_validate(job), score=float(1 - distance))
        for job, distance in rows
    ]
