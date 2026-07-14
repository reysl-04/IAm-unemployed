from sqlalchemy import delete as sa_delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.resumes.models import Resume, ResumeExtraction

async def create(db: AsyncSession, user_id: int, storage_key: str, filename: str) -> Resume:
    resume = Resume(
        user_id=user_id,
        storage_key=storage_key,
        filename=filename
    )

    db.add(resume)
    await db.commit()
    await db.refresh(resume)
    return resume

async def get_by_id(db: AsyncSession, resume_id: int) -> Resume | None:
    result = await db.execute(
        select(Resume)
        .where(Resume.id == resume_id)
        .options(selectinload(Resume.extraction))
    )
    return result.scalar_one_or_none()


async def get_all_for_user(db: AsyncSession, user_id: int) -> list[Resume]:
    result = await db.execute(
        select(Resume)
        .where(Resume.user_id == user_id)
        .options(selectinload(Resume.extraction))
        .order_by(Resume.created_at.desc())
    )
    return list(result.scalars().all())


async def delete_resume(db: AsyncSession, resume_id: int) -> None:
    await db.execute(sa_delete(Resume).where(Resume.id == resume_id))
    await db.commit()

# Executes on resume upload
async def create_extraction(db: AsyncSession, resume_id: int) -> ResumeExtraction:
    extraction = ResumeExtraction(resume_id=resume_id, status="pending")
    db.add(extraction)
    await db.commit()
    await db.refresh(extraction)
    return extraction

# Executes on arq job initialization
async def update_extraction_status(db: AsyncSession, resume_id: int, status: str) -> None:
    result = await db.execute(
        select(ResumeExtraction)
        .where(ResumeExtraction.resume_id == resume_id)
    )

    extraction = result.scalar_one_or_none()
    if extraction is not None:
        extraction.status = status
        await db.commit()


# Executes when the arq worker finishes processing a resume
async def save_extraction_result(
    db: AsyncSession,
    resume_id: int,
    raw_text: str,
    structured_profile: dict,
    embedding: list[float],
) -> None:
    result = await db.execute(
        select(ResumeExtraction)
        .where(ResumeExtraction.resume_id == resume_id)
    )

    extraction = result.scalar_one_or_none()
    if extraction is not None:
        extraction.raw_text = raw_text
        extraction.structured_profile = structured_profile
        extraction.embedding = embedding
        extraction.status = "done"
        await db.commit()