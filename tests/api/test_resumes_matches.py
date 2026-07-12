import pytest

from app.core import storage
from app.core.dependencies import get_arq_pool, get_current_user
from app.main import app
from app.modules.jobs.models import Job
from app.modules.matches.repository import save_matches
from app.modules.resumes.models import Resume
from app.modules.resumes.repository import create_extraction, save_extraction_result
from app.modules.users.models import User


class StubArqPool:
    """Stand-in for the real arq pool: records enqueue calls instead of hitting Redis."""

    def __init__(self):
        self.jobs = []

    async def enqueue_job(self, name, *args):
        self.jobs.append((name, args))


async def seed_user(db, email: str = "alice@example.com") -> User:
    user = User(name="Alice", email=email, password_hash="x")
    db.add(user)
    await db.commit()
    return user


async def seed_resume(db, user_id: int) -> Resume:
    resume = Resume(user_id=user_id, filename="cv.pdf", storage_key="key")
    db.add(resume)
    await db.commit()
    return resume


def make_job(external_id: str) -> Job:
    return Job(
        source="test",
        external_id=external_id,
        title="Engineer",
        company="Acme",
        url="https://example.com/job",
        raw_payload={},
        content_hash=f"hash-{external_id}",
    )


async def test_confirm_enqueues_processing(client, db_session, monkeypatch):
    user = await seed_user(db_session)
    resume = await seed_resume(db_session, user.id)
    await create_extraction(db_session, resume.id)
    
    monkeypatch.setattr(storage, "create_presigned_download_url", lambda key: "http://fake")

    stub = StubArqPool()
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_arq_pool] = lambda: stub

    resp = await client.post(f"/resumes/{resume.id}/confirm")

    assert resp.status_code == 202
    assert stub.jobs == [("process_resume", (resume.id,))]


async def test_matches_returns_409_when_not_processed(client, db_session):
    user = await seed_user(db_session)
    resume = await seed_resume(db_session, user.id)
    await create_extraction(db_session, resume.id)

    app.dependency_overrides[get_current_user] = lambda: user

    resp = await client.get(f"/resumes/{resume.id}/matches")

    assert resp.status_code == 409


async def test_matches_returns_404_for_other_users_resume(client, db_session):
    owner = await seed_user(db_session, email="owner@example.com")
    other = await seed_user(db_session, email="other@example.com")
    resume = await seed_resume(db_session, owner.id)

    app.dependency_overrides[get_current_user] = lambda: other 

    resp = await client.get(f"/resumes/{resume.id}/matches")

    assert resp.status_code == 404


async def test_matches_returns_ranked_list(client, db_session):
    user = await seed_user(db_session)
    resume = await seed_resume(db_session, user.id)
    await create_extraction(db_session, resume.id)
    await save_extraction_result(db_session, resume.id, "raw", {"skills": []}, [0.1] * 1024)

    job_a = make_job("a")
    job_b = make_job("b")
    db_session.add_all([job_a, job_b])
    await db_session.commit()
    await save_matches(db_session, resume.id, [(job_a.id, 0.9), (job_b.id, 0.5)])

    app.dependency_overrides[get_current_user] = lambda: user

    resp = await client.get(f"/resumes/{resume.id}/matches")

    assert resp.status_code == 200
    body = resp.json()
    assert [m["job"]["id"] for m in body] == [job_a.id, job_b.id]
    assert body[0]["score"] == pytest.approx(0.9)
