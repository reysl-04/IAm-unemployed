from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app.modules.jobs.models import Job
from app.modules.jobs.repository import (
    list_active_jobs,
    match_jobs_by_embedding,
    upsert_jobs,
)
from app.modules.jobs.schemas import NormalizedJob


def make_job(
    external_id: str,
    last_seen_at: datetime,
    *,
    is_active: bool = True,
    embedding: list[float] | None = None,
) -> Job:
    """Build a Job with valid defaults; each test overrides only what it cares about."""
    return Job(
        source="test",
        external_id=external_id,
        title="Engineer",
        company="Acme",
        url="https://example.com/job",
        raw_payload={},
        content_hash=f"hash-{external_id}",
        last_seen_at=last_seen_at,
        is_active=is_active,
        embedding=embedding,
    )


def vec(*head: float) -> list[float]:
    """A 1024-dim embedding with the given leading values; zeros for the rest."""
    v = [0.0] * 1024
    for i, value in enumerate(head):
        v[i] = value
    return v


def make_normalized_job(external_id: str, *, title: str = "Engineer") -> NormalizedJob:
    """Build a NormalizedJob (what a source feed hands to upsert_jobs)."""
    return NormalizedJob(
        source="test",
        external_id=external_id,
        title=title,
        company="Acme",
        url="https://example.com/job",
        raw_payload={},
    )


T1 = datetime(2026, 1, 1, tzinfo=timezone.utc)
T2 = datetime(2026, 2, 1, tzinfo=timezone.utc)
T3 = datetime(2026, 3, 1, tzinfo=timezone.utc)
T4 = datetime(2026, 4, 1, tzinfo=timezone.utc)


async def test_returns_active_jobs_newest_first_and_excludes_inactive(db_session):
    db_session.add_all(
        [
            make_job("a", T1),
            make_job("b", T2),
            make_job("c", T3),
            make_job("d", T3, is_active=False),
        ]
    )
    await db_session.commit()

    jobs = await list_active_jobs(db_session, limit=10)

    assert [j.external_id for j in jobs] == ["c", "b", "a"]


async def test_returns_empty_when_no_active_jobs(db_session):
    db_session.add_all(
        [
            make_job("a", T1, is_active=False),
            make_job("b", T2, is_active=False),
        ]
    )
    await db_session.commit()

    jobs = await list_active_jobs(db_session, limit=10)

    assert jobs == []


async def test_cursor_walks_every_page_without_overlap(db_session):
    db_session.add_all(
        [
            make_job("a", T1),
            make_job("b", T2),
            make_job("c", T3),
            make_job("d", T4),
        ]
    )
    await db_session.commit()

    page1 = await list_active_jobs(db_session, limit=2)
    assert [j.external_id for j in page1] == ["d", "c"]

    last = page1[-1]
    page2 = await list_active_jobs(
        db_session, limit=2, cursor=(last.last_seen_at, last.id)
    )
    assert [j.external_id for j in page2] == ["b", "a"]

    last = page2[-1]
    page3 = await list_active_jobs(
        db_session, limit=2, cursor=(last.last_seen_at, last.id)
    )

    assert page3 == []


async def test_upsert_inserts_new_jobs(db_session):
    await upsert_jobs(
        db_session,
        "test",
        [make_normalized_job("a"), make_normalized_job("b")],
    )

    jobs = (await db_session.scalars(select(Job))).all()
    assert {j.external_id for j in jobs} == {"a", "b"}
    assert all(j.is_active for j in jobs)


async def test_upsert_updates_changed_job_and_clears_embedding(db_session):
    await upsert_jobs(db_session, "test", [make_normalized_job("a", title="Engineer")])

    job = await db_session.scalar(select(Job).where(Job.external_id == "a"))
    job.embedding = [0.0] * 1024  # pretend the worker already embedded it
    await db_session.commit()

    await upsert_jobs(
        db_session, "test", [make_normalized_job("a", title="Senior Engineer")]
    )

    db_session.expire_all()  # upsert writes via SQL, so drop cached ORM objects
    job = await db_session.scalar(select(Job).where(Job.external_id == "a"))
    assert job.title == "Senior Engineer"
    assert job.embedding is None 


async def test_upsert_deactivates_jobs_missing_from_feed(db_session):
    await upsert_jobs(
        db_session,
        "test",
        [make_normalized_job("a"), make_normalized_job("b")],
    )

    await upsert_jobs(db_session, "test", [make_normalized_job("a")])

    db_session.expire_all()
    jobs = {j.external_id: j for j in (await db_session.scalars(select(Job))).all()}
    assert jobs["a"].is_active is True
    assert jobs["b"].is_active is False


async def test_upsert_unchanged_job_keeps_embedding_and_bumps_last_seen(db_session):
    await upsert_jobs(db_session, "test", [make_normalized_job("a")])
    job = await db_session.scalar(select(Job).where(Job.external_id == "a"))
    job.embedding = vec(1.0)
    job.last_seen_at = T1  # pretend it was last seen long ago
    await db_session.commit()

    await upsert_jobs(db_session, "test", [make_normalized_job("a")])

    db_session.expire_all()
    job = await db_session.scalar(select(Job).where(Job.external_id == "a"))
    assert job.embedding is not None  # same content -> no re-embed needed
    assert job.last_seen_at > T1


async def test_upsert_empty_feed_deactivates_nothing(db_session):
    await upsert_jobs(db_session, "test", [make_normalized_job("a")])

    await upsert_jobs(db_session, "test", [])

    db_session.expire_all()
    job = await db_session.scalar(select(Job).where(Job.external_id == "a"))
    assert job.is_active is True


async def test_upsert_handles_duplicate_ids_in_one_feed(db_session):
    await upsert_jobs(
        db_session,
        "test",
        [make_normalized_job("a", title="Old"), make_normalized_job("a", title="New")],
    )

    jobs = (await db_session.scalars(select(Job))).all()
    assert [(j.external_id, j.title) for j in jobs] == [("a", "New")]


async def test_upsert_spans_multiple_batches(db_session):
    feed = [make_normalized_job(str(i)) for i in range(1201)]  # 3 batches of <=500

    await upsert_jobs(db_session, "test", feed)
    await upsert_jobs(db_session, "test", feed[:700])

    db_session.expire_all()
    jobs = (await db_session.scalars(select(Job))).all()
    assert len(jobs) == 1201
    assert sum(j.is_active for j in jobs) == 700


async def test_match_returns_closest_first(db_session):
    db_session.add_all(
        [
            make_job("near", T1, embedding=vec(1.0)),       
            make_job("mid", T1, embedding=vec(1.0, 1.0)),   
            make_job("far", T1, embedding=vec(0.0, 1.0)),  
        ]
    )
    await db_session.commit()

    results = await match_jobs_by_embedding(db_session, vec(1.0), limit=10)

    ids = [job.external_id for job, _ in results]
    distances = [distance for _, distance in results]
    assert ids == ["near", "mid", "far"]
    assert distances == sorted(distances)        
    assert distances[0] == pytest.approx(0.0)      


async def test_match_excludes_inactive_and_unembedded(db_session):
    db_session.add_all(
        [
            make_job("good", T1, embedding=vec(1.0)),
            make_job("inactive", T1, is_active=False, embedding=vec(1.0)),
            make_job("no_vec", T1, embedding=None),
        ]
    )
    await db_session.commit()

    results = await match_jobs_by_embedding(db_session, vec(1.0), limit=10)

    assert [job.external_id for job, _ in results] == ["good"]


async def test_match_respects_limit(db_session):
    db_session.add_all(
        [
            make_job("near", T1, embedding=vec(1.0)),
            make_job("mid", T1, embedding=vec(1.0, 1.0)),
            make_job("far", T1, embedding=vec(0.0, 1.0)),
        ]
    )
    await db_session.commit()

    results = await match_jobs_by_embedding(db_session, vec(1.0), limit=2)

    assert [job.external_id for job, _ in results] == ["near", "mid"]
