from app.modules.jobs.models import Job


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


async def test_list_jobs_returns_shape(client, db_session):
    db_session.add_all([make_job("a"), make_job("b")])
    await db_session.commit()

    resp = await client.get("/jobs")

    assert resp.status_code == 200
    body = resp.json()
    assert set(body) >= {"jobs", "next_cursor"}
    assert len(body["jobs"]) == 2


async def test_list_jobs_respects_limit(client, db_session):
    db_session.add_all([make_job("a"), make_job("b"), make_job("c")])
    await db_session.commit()

    resp = await client.get("/jobs?limit=2")

    assert resp.status_code == 200
    body = resp.json()
    assert len(body["jobs"]) == 2
    assert body["next_cursor"] is not None  # a full page implies there may be more


async def test_get_job_returns_404_for_missing(client):
    resp = await client.get("/jobs/999999")

    assert resp.status_code == 404
