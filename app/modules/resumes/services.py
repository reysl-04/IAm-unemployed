from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import storage
from app.modules.jobs import repository as jobs_repository
from app.modules.jobs.schemas import JobOut
from app.modules.resumes import repository
from app.modules.resumes.schemas import (
    JobMatch,
    PresignedUploadResponse,
    ResumePublic,
    ResumeWithDownloadUrl
)

async def initiate_upload(
        db: AsyncSession,
        user_id: int,
        filename: str,
        file_size: int,
        max_size_bytes: int = 5000000,
) -> PresignedUploadResponse:
    
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only PDF files are accepted"
        )
    
    if file_size > max_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"FIle exceeds the {max_size_bytes // (1024 * 1024)}MB limit"
        )
    
    key = storage.generate_upload_key(user_id, filename)

    resume = await repository.create(
        db,
        user_id=user_id,
        storage_key=key,
        filename=filename
    )

    await repository.create_extraction(db, resume.id)

    upload_url = storage.create_presigned_upload_url(key)

    return PresignedUploadResponse(
        resume_id=resume.id, 
        upload_url=upload_url, 
        storage_key=key
    )

async def get_resume(db: AsyncSession, resume_id: int, requesting_user_id: int) -> ResumeWithDownloadUrl:
    NotFoundError = HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found"
        )
    
    resume = await repository.get_by_id(db, resume_id)

    if resume is None:
        raise NotFoundError

    if resume.user_id != requesting_user_id: # type: ignore
        raise NotFoundError
    
    download_url = storage.create_presigned_download_url(resume.storage_key) # type: ignore

    return ResumeWithDownloadUrl(
        **ResumePublic.model_validate(resume).model_dump(),
        download_url=download_url
    )

async def list_resumes(db: AsyncSession, user_id: int) -> list[ResumePublic]:
    resumes = await repository.get_all_for_user(db, user_id)
    return [ResumePublic.model_validate(r) for r in resumes]


async def get_matches(
    db: AsyncSession, resume_id: int, requesting_user_id: int, limit: int = 20
) -> list[JobMatch]:
    resume = await repository.get_by_id(db, resume_id)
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