import re

from arq import cron
from arq.connections import RedisSettings
from sqlalchemy import select, update

from app.core.config import settings
from app.core.database import AsyncSessionlocal
from app.core.embeddings import embed_texts

from app.modules.jobs.models import Job
from app.modules.jobs.repository import upsert_jobs
from app.modules.auth.tasks import send_verification_email
from app.modules.jobs.services import AdzunaAdapter, AIDevJobsAdapter, RemoteOKAdapter
from app.modules.resumes.tasks import process_resume
from app.modules.users.tasks import delete_storage_objects

_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(text: str) -> str:
    return _TAG_RE.sub(" ", text)


async def ingest_remoteok(ctx) -> None:
    adapter = RemoteOKAdapter()
    jobs = await adapter.fetch()
    async with AsyncSessionlocal() as session:
        await upsert_jobs(session, adapter.source_name, jobs)


async def ingest_ai_dev_jobs(ctx) -> None:
    adapter = AIDevJobsAdapter(api_key=settings.ai_dev_jobs_api_key)
    jobs = await adapter.fetch()
    async with AsyncSessionlocal() as session:
        await upsert_jobs(session, adapter.source_name, jobs)


async def ingest_adzuna(ctx) -> None:
    adapter = AdzunaAdapter(
        app_id=settings.adzuna_app_id,
        app_key=settings.adzuna_app_key,
        countries=settings.adzuna_countries,
    )
    jobs = await adapter.fetch()
    async with AsyncSessionlocal() as session:
        await upsert_jobs(session, adapter.source_name, jobs)


async def backfill_job_embeddings(ctx) -> None:
    # Read the jobs still missing a vector, then RELEASE the connection. We must
    # not hold it open across the embedding call below: on the free tier that
    # call can sleep for minutes (rate-limit backoffs), long enough for a managed
    # Postgres like Neon to reap the idle connection out from under us.
    async with AsyncSessionlocal() as session:
        result = await session.execute(
            select(Job.id, Job.title, Job.company, Job.description)
            .where(Job.embedding.is_(None), Job.is_active.is_(True))
            .limit(200)
        )
        rows = result.all()

    if not rows:
        return

    texts = [
        f"{row.title}\n{row.company}\n{_strip_html(row.description or '')[:2000]}"
        for row in rows
    ]
    embeddings = await embed_texts(texts, input_type="document")

    # Fresh connection for the write-back, now that the slow part is done.
    async with AsyncSessionlocal() as session:
        for row, embedding in zip(rows, embeddings):
            await session.execute(
                update(Job).where(Job.id == row.id).values(embedding=embedding)
            )
        await session.commit()


class WorkerSettings:
    functions = [
        ingest_remoteok,
        ingest_adzuna,
        ingest_ai_dev_jobs,
        backfill_job_embeddings,
        process_resume,
        send_verification_email,
        delete_storage_objects,
    ]
    cron_jobs = [
        cron(ingest_remoteok, hour={12}, minute=0),
        cron(ingest_adzuna, hour={12}, minute=30),
        cron(ingest_ai_dev_jobs, hour={12}, minute=45),

        cron(backfill_job_embeddings, minute={0, 30}),
    ]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)