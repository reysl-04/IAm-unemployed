import asyncio

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.dependencies import get_arq_pool
from app.core.rate_limit import limiter
from app.main import app as fastapi_app  # aliased: `import app.modules...` below rebinds bare `app`

import app.modules.users.models      # noqa: F401
import app.modules.resumes.models    # noqa: F401
import app.modules.jobs.models       # noqa: F401
import app.modules.matches.models    # noqa: F401

# Rate limiting is disabled in tests so it doesn't interfere; test_login_is_rate_limited re-enables it.
limiter.enabled = False

# Separate test database
_base_url = make_url(settings.database_url)
TEST_DB_NAME = f"{_base_url.database}_test"
TEST_DATABASE_URL = _base_url.set(database=TEST_DB_NAME)

ADMIN_DATABASE_URL = _base_url.set(database="postgres")


async def _prepare() -> None:
    admin_engine = create_async_engine(ADMIN_DATABASE_URL, isolation_level="AUTOCOMMIT")
    # Connet db, or create if doesnt exist
    async with admin_engine.connect() as conn:
        exists = await conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": TEST_DB_NAME},
        )
        if not exists:
            await conn.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))
    await admin_engine.dispose()

    # pgvector install and create tables
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        # Rebuild the schema each session so model changes (e.g. new columns) always apply.
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def _prepare_test_database():
    asyncio.run(_prepare())


@pytest_asyncio.fixture
async def db_session():
    engine = create_async_engine(TEST_DATABASE_URL)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    async with Session() as session:
        yield session          

    async with engine.begin() as conn:
        tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    await engine.dispose()


@pytest_asyncio.fixture
async def worker_sessionmaker():
    """A sessionmaker on the test DB, for code that opens its own session (the arq worker)."""
    engine = create_async_engine(TEST_DATABASE_URL)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


class _StubArqPool:
    """Records enqueue calls instead of hitting Redis (for endpoints that queue jobs)."""

    def __init__(self):
        self.jobs = []

    async def enqueue_job(self, name, *args):
        self.jobs.append((name, args))


@pytest_asyncio.fixture
async def client(db_session):
    """Drives the real FastAPI app in-process (no network); DB + arq pool point at test doubles."""
    fastapi_app.dependency_overrides[get_db] = lambda: db_session
    fastapi_app.dependency_overrides[get_arq_pool] = lambda: _StubArqPool()
    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    fastapi_app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def arq_stub():
    """A stable stub arq pool you can assert against; overrides the client's throwaway one."""
    stub = _StubArqPool()
    fastapi_app.dependency_overrides[get_arq_pool] = lambda: stub
    yield stub
    fastapi_app.dependency_overrides.pop(get_arq_pool, None)
