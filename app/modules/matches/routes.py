from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user

from app.modules.matches import services
from app.modules.matches.schemas import JobMatch
from app.modules.users.models import User

router = APIRouter(tags=["matches"])


@router.get("/resumes/{resume_id}/matches", response_model=list[JobMatch])
async def get_matches(
    resume_id: int,
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[JobMatch]:
    return await services.get_matches(db, resume_id, current_user.id, limit)
