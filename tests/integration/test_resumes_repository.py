from datetime import datetime

from app.modules.resumes.models import Resume
from app.modules.resumes.repository import (
    create_extraction,
    get_all_for_user,
    get_by_id,
    save_extraction_result,
)
from app.modules.users.models import User


async def seed_user(db, email: str = "alice@example.com") -> User:
    user = User(name="Alice", email=email, password_hash="x")
    db.add(user)
    await db.commit()
    return user


async def seed_resume(db, user_id: int, *, filename: str = "cv.pdf", created_at=None) -> Resume:
    resume = Resume(user_id=user_id, filename=filename, storage_key="key")
    if created_at is not None:
        resume.created_at = created_at
    db.add(resume)
    await db.commit()
    return resume


async def test_save_extraction_result_persists_profile_and_embedding(db_session):
    user = await seed_user(db_session)
    resume = await seed_resume(db_session, user.id)
    await create_extraction(db_session, resume.id)  # starts as status "pending"

    await save_extraction_result(
        db_session,
        resume.id,
        raw_text="raw resume text",
        structured_profile={"skills": ["Python", "SQL"], "titles": ["Engineer"]},
        embedding=[0.1] * 1024,
    )

    resume_id = resume.id
    db_session.expire_all()  # drop the cache so we assert what really persisted
    loaded = await get_by_id(db_session, resume_id)
    ext = loaded.extraction # type: ignore

    assert ext.status == "done" # type: ignore
    assert ext.raw_text == "raw resume text" # type: ignore
    assert ext.structured_profile == {"skills": ["Python", "SQL"], "titles": ["Engineer"]} # type: ignore
    assert ext.embedding is not None # type: ignore
    assert len(ext.embedding) == 1024 # type: ignore


D1 = datetime(2026, 1, 1)
D2 = datetime(2026, 2, 1)


async def test_get_all_for_user_returns_only_that_users_resumes_newest_first(db_session):
    user_a = await seed_user(db_session, email="a@example.com")
    user_b = await seed_user(db_session, email="b@example.com")

    await seed_resume(db_session, user_a.id, filename="older.pdf", created_at=D1)
    await seed_resume(db_session, user_a.id, filename="newer.pdf", created_at=D2)
    await seed_resume(db_session, user_b.id, filename="b.pdf")

    results = await get_all_for_user(db_session, user_a.id)

    assert [r.filename for r in results] == ["newer.pdf", "older.pdf"]
