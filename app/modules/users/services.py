from arq import ArqRedis
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.resumes import repository as resumes_repository
from app.modules.users import repository
from app.modules.users.schemas import userPublic

async def get_profile(db: AsyncSession, user_id: int) -> userPublic:
    user = await repository.get_by_id(db, user_id)
    if not user:
        raise KeyError(f"User {user_id} not found")

    return userPublic.model_validate(user)


async def delete_account(db: AsyncSession, arq: ArqRedis, user_id: int) -> None:
    # Capture the storage keys before deleting the user: the resume rows (and their
    # keys) vanish with the cascade. Delete the account synchronously so success
    # means it is really gone, then hand the slow R2 cleanup to the worker.
    resumes = await resumes_repository.get_all_for_user(db, user_id)
    keys = [resume.storage_key for resume in resumes]

    await repository.delete_user(db, user_id)

    if keys:
        await arq.enqueue_job("delete_storage_objects", keys)