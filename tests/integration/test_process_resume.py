import pytest

from app.core import llm, pdf, storage
from app.modules.jobs.models import Job
from app.modules.matches.repository import get_by_resume
from app.modules.resumes import tasks
from app.modules.resumes.models import Resume
from app.modules.resumes.repository import create_extraction, get_by_id
from app.modules.users.models import User

PROFILE = {"summary": "Backend developer", "titles": ["Engineer"], "skills": ["Python", "SQL"]}


def vec(*head: float) -> list[float]:
    v = [0.0] * 1024
    for i, value in enumerate(head):
        v[i] = value
    return v


async def seed_user(db) -> User:
    user = User(name="Alice", email="alice@example.com", password_hash="x")
    db.add(user)
    await db.commit()
    return user


async def seed_resume(db, user_id: int) -> Resume:
    resume = Resume(user_id=user_id, filename="cv.pdf", storage_key="resumes/1/cv.pdf")
    db.add(resume)
    await db.commit()
    return resume


def make_job(external_id: str, embedding: list[float]) -> Job:
    return Job(
        source="test",
        external_id=external_id,
        title="Engineer",
        company="Acme",
        url="https://example.com/job",
        raw_payload={},
        content_hash=f"hash-{external_id}",
        embedding=embedding,
    )


async def test_process_resume_happy_path(db_session, worker_sessionmaker, monkeypatch):
    user = await seed_user(db_session)
    resume = await seed_resume(db_session, user.id)
    resume_id = resume.id 
    await create_extraction(db_session, resume_id)
    db_session.add_all([make_job("near", vec(1.0)), make_job("far", vec(0.0, 1.0))])
    await db_session.commit()

    monkeypatch.setattr(storage, "download_bytes", lambda key: b"fake-pdf")
    monkeypatch.setattr(pdf, "extract_text", lambda data: "raw resume text")

    async def fake_extract_profile(raw_text):
        return PROFILE

    monkeypatch.setattr(llm, "extract_profile", fake_extract_profile)

    async def fake_embed(texts, input_type):
        return [vec(1.0)]

    monkeypatch.setattr(tasks, "embed_texts", fake_embed)
    monkeypatch.setattr(tasks, "AsyncSessionlocal", worker_sessionmaker)

    await tasks.process_resume({}, resume_id)

    db_session.expire_all()
    loaded = await get_by_id(db_session, resume_id)
    ext = loaded.extraction # type: ignore
    assert ext.status == "done" # type: ignore
    assert ext.structured_profile == PROFILE # type: ignore
    assert ext.embedding is not None # type: ignore
    assert len(ext.embedding) == 1024 # type: ignore

    matches = await get_by_resume(db_session, resume_id, limit=10)
    assert [job.external_id for job, _ in matches] == ["near", "far"]


async def test_process_resume_marks_failed_when_a_step_errors(
    db_session, worker_sessionmaker, monkeypatch
):
    user = await seed_user(db_session)
    resume = await seed_resume(db_session, user.id)
    resume_id = resume.id
    await create_extraction(db_session, resume_id)

    monkeypatch.setattr(storage, "download_bytes", lambda key: b"fake-pdf")
    monkeypatch.setattr(pdf, "extract_text", lambda data: "raw resume text")

    async def boom(raw_text):
        raise RuntimeError("Groq is down")

    monkeypatch.setattr(llm, "extract_profile", boom)
    monkeypatch.setattr(tasks, "AsyncSessionlocal", worker_sessionmaker)

    with pytest.raises(RuntimeError):
        await tasks.process_resume({}, resume_id)

    db_session.expire_all()
    loaded = await get_by_id(db_session, resume_id)
    assert loaded.extraction.status == "failed" # type: ignore
