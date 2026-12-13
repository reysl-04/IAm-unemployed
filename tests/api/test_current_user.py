"""API tests for get_current_user (app/core/dependencies.py), exercised through GET /me.

Other API tests override get_current_user to focus on their own logic, so this file is
where the real auth check runs: header parsing (HTTPBearer), JWT decoding, and the user lookup.
"""

from datetime import datetime, timedelta, timezone  # noqa: F401  (for building custom tokens)

import jwt  # noqa: F401
from sqlalchemy import select


from app.core.config import settings  # noqa: F401
from app.core.security import create_verification_token, create_access_token
from app.modules.users.models import User

REGISTER = {"name": "Alice", "email": "alice@example.com", "password": "supersecret"}
LOGIN = {"email": REGISTER["email"], "password": REGISTER["password"]}

def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# 1. Flow test: register -> verify -> login -> use the token login returned.
async def test_login_token_grants_access_to_me(client, db_session):
    await client.post("/auth/register", json=REGISTER)
    user = (
        await db_session.execute(select(User).where(User.email == REGISTER["email"]))
    ).scalar_one()
    await client.get(f"/auth/verify?token={create_verification_token(user.id)}")
    token = (await client.post("/auth/login", json=LOGIN)).json()["access_token"]

    resp = await client.get("/me", headers=auth(token))

    assert resp.status_code == 200
    assert resp.json()["email"] == REGISTER["email"]

# 2. expired token
async def test_expired_token_is_rejected(client):
    past = datetime.now(timezone.utc) - timedelta(minutes=5)
    payload = {"sub": "1", "type": "access", "iat": past - timedelta(minutes=15), "exp": past}
    token = jwt.encode(payload, settings.jwt_access_secret, algorithm=settings.jwt_algorithm)

    resp = await client.get("/me", headers=auth(token))

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Access Token Expired"

# 3. token signed with the wrong secret
async def test_token_signed_with_wrong_secret(client):
    payload = {"sub": "1", "type": "access", "iat": datetime.now(timezone.utc), "exp": datetime.now(timezone.utc) + timedelta(minutes=15)}
    token = jwt.encode(payload, "wrong secret", algorithm=settings.jwt_algorithm)

    resp = await client.get("/me", headers=auth(token))

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Could not validate credentials"

# 4. token with the wrong "type"
async def test_token_with_wrong_type(client):
    payload = {"sub": "1", "type": "refresh", "iat": datetime.now(timezone.utc), "exp": datetime.now(timezone.utc) + timedelta(minutes=15)}
    token = jwt.encode(payload, settings.jwt_access_secret, algorithm=settings.jwt_algorithm)

    resp = await client.get("/me", headers=auth(token))

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Could not validate credentials"


# 5. access token without "sub"
async def test_token_without_sub(client):
    payload = {"type": "access", "iat": datetime.now(timezone.utc), "exp": datetime.now(timezone.utc) + timedelta(minutes=15)}
    token = jwt.encode(payload, settings.jwt_access_secret, algorithm=settings.jwt_algorithm)

    resp = await client.get("/me", headers=auth(token))

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Could not validate credentials"


# 6. valid access token for a user id that doesn't exist
async def test_token_for_unknown_user(client):
    resp = await client.get("/me", headers=auth(create_access_token(999)))
    assert resp.status_code == 401