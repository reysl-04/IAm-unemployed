from contextlib import asynccontextmanager

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import FastAPI

from app.core.config import settings

from app.modules.auth.routes import router as auth_router
from app.modules.users.routes import router as users_router
from app.modules.resumes.routes import router as resumes_router
from app.modules.jobs.routes import router as jobs_router
from app.modules.matches.routes import router as matches_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Shared arq connection pool used by routes to enqueue background jobs.
    app.state.arq = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    yield
    await app.state.arq.aclose()


app = FastAPI(lifespan=lifespan)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(resumes_router)
app.include_router(jobs_router)
app.include_router(matches_router)


@app.get("/health")
def health():
    return {"Healt": "ok"}