from contextlib import asynccontextmanager

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.config import settings
from app.core.rate_limit import limiter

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

# Rate limiting (slowapi): expose the limiter and return 429 when a limit is exceeded.
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler) # type: ignore

# CORS: only the configured browser origins may call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(resumes_router)
app.include_router(jobs_router)
app.include_router(matches_router)


@app.api_route("/health", methods=["GET", "HEAD"])
def health():
    return {"status": "ok"}