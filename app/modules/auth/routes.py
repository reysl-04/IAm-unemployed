from arq import ArqRedis
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import get_arq_pool, get_current_user
from app.core.rate_limit import limiter

from app.modules.auth import services
from app.modules.auth.schemas import (
    AccessTokenResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResendVerificationRequest,
)

from app.modules.users.models import User

REFRESH_COOKIE = "refresh_token"

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_refresh_cookie(response: Response, token: str) -> None:
    # httpOnly so JS can't read it; scoped to /auth so it only rides along on
    # the refresh/logout calls that need it.
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,  # type: ignore[arg-type]
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        path="/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path="/auth")

@router.post("/register", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def register_route(
    request: Request,
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
    arq: ArqRedis = Depends(get_arq_pool),
    ):
    return await services.register(db, arq, payload.name, payload.email, payload.password)

@router.post("/login", response_model=AccessTokenResponse)
@limiter.limit("5/minute")
async def login_route(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
    ):
    tokens = await services.login(db, payload.email, payload.password)
    _set_refresh_cookie(response, tokens.refresh_token)
    return AccessTokenResponse(access_token=tokens.access_token)

@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout_route(
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    ):
    await services.logout(db, current_user.id)
    _clear_refresh_cookie(response)

@router.post("/refresh", response_model=AccessTokenResponse)
async def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    if refresh_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="missing refresh token",
        )
    tokens = await services.refresh(db, refresh_token)
    _set_refresh_cookie(response, tokens.refresh_token)
    return AccessTokenResponse(access_token=tokens.access_token)

@router.get("/verify", response_model=MessageResponse)
async def verify_route(
    token: str,
    db: AsyncSession = Depends(get_db),
):
    return await services.verify_email(db, token)

@router.post("/resend-verification", response_model=MessageResponse)
@limiter.limit("5/minute")
async def resend_verification_route(
    request: Request,
    payload: ResendVerificationRequest,
    db: AsyncSession = Depends(get_db),
    arq: ArqRedis = Depends(get_arq_pool),
    ):
    return await services.resend_verification(db, arq, payload.email)