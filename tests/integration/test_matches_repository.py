import pytest

from app.modules.jobs.models import Job
from app.modules.matches.repository import get_by_resume, save_matches
from app.modules.resumes.models import Resume
from app.modules.users.models import User


async def seed_user(db) -> User:
    user = User(name="Alice", email="alice@example.com", password_hash="x")
    db.add(user)
    await db.commit()
    return user


async def seed_resume(db, user_id: int) -> Resume:
    resume = Resume(user_id=user_id, filename="cv.pdf", storage_key="key")
    db.add(resume)
    await db.commit()
    return resume


async def seed_job(db, external_id: str) -> Job:
    job = Job(
        source="test",
        external_id=external_id,
        title="Engineer",
        company="fake-company",
        url="https://example.com/job",
        raw_payload={},
        content_hash=f"hash-{external_id}",
    )
    db.add(job)
    await db.commit()
    return job


async def test_get_by_resume_returns_scored_jobs_best_first(db_session):
    user = await seed_user(db_session)
    resume = await seed_resume(db_session, user.id)
    job_a = await seed_job(db_session, "a")
    job_b = await seed_job(db_session, "b")
    job_c = await seed_job(db_session, "c")

    await save_matches(
        db_session,
        resume.id,
        [(job_a.id, 0.9), (job_b.id, 0.5), (job_c.id, 0.7)],
    )

    results = await get_by_resume(db_session, resume.id, limit=10)

    ids = [job.external_id for job, _ in results]
    scores = [score for _, score in results]
    assert ids == ["a", "c", "b"]                  
    assert scores == pytest.approx([0.9, 0.7, 0.5])


async def test_get_by_resume_respects_limit(db_session):
    user = await seed_user(db_session)
    resume = await seed_resume(db_session, user.id)
    job_a = await seed_job(db_session, "a")
    job_b = await seed_job(db_session, "b")
    job_c = await seed_job(db_session, "c")

    await save_matches(
        db_session,
        resume.id,
        [(job_a.id, 0.9), (job_b.id, 0.5), (job_c.id, 0.7)],
    )

    results = await get_by_resume(db_session, resume.id, limit=2)

    assert [job.external_id for job, _ in results] == ["a", "c"]


async def test_save_matches_replaces_previous_snapshot(db_session):
    user = await seed_user(db_session)
    resume = await seed_resume(db_session, user.id)
    job_old = await seed_job(db_session, "old")
    job_new = await seed_job(db_session, "new")

    await save_matches(db_session, resume.id, [(job_old.id, 0.9)])
    await save_matches(db_session, resume.id, [(job_new.id, 0.5)]) 

    results = await get_by_resume(db_session, resume.id, limit=10)

    assert [job.external_id for job, _ in results] == ["new"] 


async def test_get_by_resume_isolates_by_resume(db_session):
    user = await seed_user(db_session)
    resume_a = await seed_resume(db_session, user.id)
    resume_b = await seed_resume(db_session, user.id)
    job = await seed_job(db_session, "shared")

    await save_matches(db_session, resume_a.id, [(job.id, 0.9)])
    await save_matches(db_session, resume_b.id, [(job.id, 0.5)])

    results = await get_by_resume(db_session, resume_a.id, limit=10)

    assert len(results) == 1
    assert results[0][1] == pytest.approx(0.9)
