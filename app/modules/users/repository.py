from sqlalchemy import select, exists, delete as sa_delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User

async def get_by_id(db: AsyncSession, user_id: int) -> User | None:
    result = await db.execute(
        select(User).
        where(User.id == user_id)
        )
    return result.scalar_one_or_none()

# Important tp verify account during log-in
async def get_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(
        select(User).
        where(User.email == email)
        )
    return result.scalar_one_or_none()

# Important to check email duplication
async def email_exists(db: AsyncSession, email: str) -> bool:
    result = await db.execute(
        select(
            exists(User).
            where(User.email == email)
            )
        )
    return result.scalar_one()

async def create_user(db: AsyncSession, name: str, email:str, password_hash: str) -> User:
    user = User(name=name, email=email, password_hash=password_hash)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user

async def update_rt_hash(db: AsyncSession, user_id: int, rt_hash: str | None) -> None:
    user = await get_by_id(db, user_id)
    if user:
        user.rt_hash = rt_hash
        await db.commit()

async def mark_verified(db: AsyncSession, user_id: int) -> None:
    user = await get_by_id(db, user_id)
    if user:
        user.is_verified = True
        await db.commit()


async def delete_user(db: AsyncSession, user_id: int) -> None:
    # Resumes (and their extractions and matches) are removed automatically by
    # the user_id ON DELETE CASCADE foreign keys.
    await db.execute(sa_delete(User).where(User.id == user_id))
    await db.commit()