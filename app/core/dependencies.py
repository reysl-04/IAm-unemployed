import jwt
from arq import ArqRedis
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_access_token

from app.modules.users import repository as user_repository
from app.modules.users.models import User

bearer_schema = HTTPBearer()


def get_arq_pool(request: Request) -> ArqRedis:
    return request.app.state.arq

async def get_current_user(
        credentials: HTTPAuthorizationCredentials = Depends(bearer_schema),
        db: AsyncSession = Depends(get_db)
        ) -> User:
    
    credential_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-authenticate": "Bearer"}
    )

    try:
        payload = decode_access_token(credentials.credentials)
    
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access Token Expired",
            headers={"WWW-Authenticate": "Bearer"}
        )

    except jwt.InvalidTokenError:
        raise credential_error
    
    if payload.get("type") != "access":
        raise credential_error
    
    user_id = payload.get("sub")
    if user_id is None:
        raise credential_error
    
    user = await user_repository.get_by_id(db, int(user_id))
    if user is None:
        raise credential_error
    
    return user
