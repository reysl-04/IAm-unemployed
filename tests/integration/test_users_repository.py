import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.users.repository import create_user


async def test_create_user_rejects_duplicate_email(db_session):
    await create_user(db_session, name="Alice", email="dup@example.com", password_hash="x")

    # The UNIQUE constraint on users.email must reject a second signup with the
    # same address — enforced by the database, not just app logic.
    with pytest.raises(IntegrityError):
        await create_user(
            db_session, name="Bob", email="dup@example.com", password_hash="y"
        )
