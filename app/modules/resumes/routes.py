from arq import ArqRedis
from fastapi import APIRouter, Depends, Query
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import get_arq_pool, get_current_user

from app.modules.resumes import services
from app.modules.resumes.models import ResumeExtraction
from app.modules.resumes.schemas import (
    JobMatch,
    PresignedUploadResponse,
    ResumeWithDownloadUrl,
    ResumePublic
)

from app.modules.users.models import User

router = APIRouter(prefix="/resumes", tags=["resumes"])

@router.post("/upload-url", response_model=PresignedUploadResponse, status_code=201)
async def request_upload_url(
    filename: str = Query(..., description="PDF filename"),
    file_size: int = Query(..., description="File size in bytes", gt=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> PresignedUploadResponse:
    return await services.initiate_upload(
        db=db,
        user_id=current_user.id,
        filename=filename,
        file_size=file_size,
    )

@router.get("", response_model=list[ResumePublic])
async def list_resumes(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> list[ResumePublic]:
    return await services.list_resumes(db, current_user.id)


@router.get("/{resume_id}", response_model=ResumeWithDownloadUrl)
async def get_resume(
    resume_id: int,
    current_user: User =Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> ResumeWithDownloadUrl:
    return await services.get_resume(db, resume_id, current_user.id)

@router.get("/{resume_id}/matches", response_model=list[JobMatch])
async def get_matches(
    resume_id: int,
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[JobMatch]:
    return await services.get_matches(db, resume_id, current_user.id, limit)


@router.post("/{resume_id}/confirm", status_code=202)
async def confirm_upload(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    arq: ArqRedis = Depends(get_arq_pool),
) -> None:
    # Verify ownership, then hand off the slow processing to the arq worker.
    await services.get_resume(db, resume_id, current_user.id)
    await arq.enqueue_job("process_resume", resume_id)
    return None