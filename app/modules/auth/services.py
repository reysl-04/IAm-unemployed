import jwt
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_access_token,
    create_refresh_token,

    decode_access_token,
    decode_refresh_token,

    hash_password,
    hash_refresh_token,

    verify_password
)

from app.modules.auth.schemas import TokenResponse
from app.modules.users import repository as user_repository

# Creates token on log-in & refresh
async def _issue_tokens(db: AsyncSession, user_id: int) -> TokenResponse:
    access_token = create_access_token(user_id)
    refresh_token = create_refresh_token(user_id)

    await user_repository.update_rt_hash(db, user_id, hash_refresh_token(refresh_token))
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


async def register(db: AsyncSession, name: str, email: str, password: str) -> TokenResponse:
    exists = await user_repository.email_exists(db, email)
    if exists is True:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="email already in use"
        )
    password_hash = hash_password(password)
    user = await user_repository.create_user(db, name, email, password_hash)
    tokens = await _issue_tokens(db, user.id)
    return tokens

async def login(db: AsyncSession, email: str, password: str) -> TokenResponse:
    user = await user_repository.get_by_email(db, email)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="email or password is invalid"
        )
    
    verify = verify_password(password, user.password_hash)
    if not verify:
       raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="email or password is invalid"
        )

    tokens = await _issue_tokens(db, user.id)
    return tokens

async def refresh(db: AsyncSession, refresh_token: str) -> TokenResponse:
    invalid_token = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid or expired refresh token"
        )
    
    try:
        payload = decode_refresh_token(refresh_token)
    except jwt.PyJWKError:
        raise invalid_token
    
    if payload.get("type") != "refresh":
        raise invalid_token
    
    user_id = int(payload["sub"])
    user = await user_repository.get_by_id(db, user_id)

    if user is None or user.rt_hash is None:
        raise invalid_token
    
    if user.rt_hash != hash_refresh_token(refresh_token):
        raise invalid_token

    tokens = await _issue_tokens(db, user_id)
    return tokens

async def logout(db: AsyncSession, user_id: int) -> None:
    await user_repository.update_rt_hash(db, user_id, None)