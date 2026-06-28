from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users import repository
from app.modules.users.schemas import userPublic

async def get_profile(db: AsyncSession, user_id: int) -> userPublic:
    user = await repository.get_by_id(db, user_id)
    if not user:
        raise KeyError(f"User {user_id} not found")

    return userPublic.model_validate(user)