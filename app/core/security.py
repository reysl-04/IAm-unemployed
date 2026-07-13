import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

password_hasher = PasswordHash.recommended()

# Password
def hash_password(password: str) -> str:
    return password_hasher.hash(password)

def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)

# Access & Refresh Tokens
def hash_refresh_token(token: str) -> str:
    encoding = token.encode()
    hashing = hashlib.sha256(encoding)
    digest = hashing.hexdigest()

    return digest

def create_access_token(user_id: int):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
        "type": "access",
        "jti": secrets.token_hex(16)
    }
    return jwt.encode(payload, settings.jwt_access_secret, algorithm=settings.jwt_algorithm)

def create_refresh_token(user_id: int):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(days=settings.refresh_token_expire_days),
        "type": "refresh",
        "jti": secrets.token_hex(16)
    }
    return jwt.encode(payload, settings.jwt_refresh_secret, algorithm=settings.jwt_algorithm)

def decode_access_token(token: str):
    return jwt.decode(token, settings.jwt_access_secret, algorithms=[settings.jwt_algorithm])

def decode_refresh_token(token: str):
    return jwt.decode(token, settings.jwt_refresh_secret, algorithms=[settings.jwt_algorithm])

def create_verification_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(hours=24),
        "type": "verify",
        "jti": secrets.token_hex(16),
    }
    return jwt.encode(payload, settings.jwt_access_secret, algorithm=settings.jwt_algorithm)

def decode_verification_token(token: str):
    return jwt.decode(token, settings.jwt_access_secret, algorithms=[settings.jwt_algorithm])