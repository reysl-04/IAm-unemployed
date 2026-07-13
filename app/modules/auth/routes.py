from arq import ArqRedis
from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_arq_pool, get_current_user
from app.core.rate_limit import limiter

from app.modules.auth import services
from app.modules.auth.schemas import (
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    RefreshRequest,
    ResendVerificationRequest,
    TokenResponse
)

from app.modules.users.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def register_route(
    request: Request,
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
    arq: ArqRedis = Depends(get_arq_pool),
    ):
    return await services.register(db, arq, payload.name, payload.email, payload.password)

@router.post("/login",response_model=TokenResponse)
@limiter.limit("5/minute")
async def login_route(
    request: Request,
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db)
    ):
    return await services.login(db, payload.email, payload.password)

@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout_route(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
    ):
    return await services.logout(db, current_user.id)
    
@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    payload: RefreshRequest,
    db: AsyncSession = Depends(get_db)
):
    return await services.refresh(db, payload.refresh_token)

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