from sqlalchemy import select

from app.modules.users.models import User


async def test_can_insert_and_read(db_session):
    db_session.add(User(name="Alice", email="alice@example.com", password_hash="x"))
    await db_session.commit()

    user = (
        await db_session.execute(select(User).where(User.email == "alice@example.com"))
    ).scalar_one()
    assert user.name == "Alice"


async def test_starts_with_a_clean_db(db_session):
    users = (await db_session.execute(select(User))).scalars().all()
    assert users == []
