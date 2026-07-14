from arq import ArqRedis
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_arq_pool, get_current_user

from app.modules.users import services
from app.modules.users.models import User
from app.modules.users.schemas import userPublic

router = APIRouter(prefix="/me", tags=["users"])

@router.get("",response_model=userPublic)
async def read_current_user(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> userPublic:
    return await services.get_profile(db, current_user.id)


@router.delete("", status_code=204)
async def delete_current_user(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    arq: ArqRedis = Depends(get_arq_pool),
) -> None:
    await services.delete_account(db, arq, current_user.id)
    return None

