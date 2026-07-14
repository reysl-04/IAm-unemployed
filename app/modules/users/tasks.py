import asyncio

from app.core import storage


async def delete_storage_objects(ctx, keys: list[str]) -> None:
    # Background cleanup of a user's uploaded files after their account is deleted.
    await asyncio.to_thread(storage.delete_objects, keys)
