from sqlalchemy import select

from app.core.rate_limit import limiter
from app.core.security import create_verification_token
from app.modules.users.models import User

REGISTER = {"name": "Alice", "email": "alice@example.com", "password": "supersecret"}
LOGIN = {"email": REGISTER["email"], "password": REGISTER["password"]}


async def test_register_creates_unverified_user_and_queues_email(client, db_session, arq_stub):
    resp = await client.post("/auth/register", json=REGISTER)

    assert resp.status_code == 201
    assert arq_stub.jobs[0][0] == "send_verification_email"  # email handed to the worker

    user = (
        await db_session.execute(select(User).where(User.email == REGISTER["email"]))
    ).scalar_one()
    assert user.is_verified is False  # not verified yet -> no login tokens issued


async def test_register_rejects_short_password(client):
    resp = await client.post(
        "/auth/register",
        json={"name": "Alice", "email": "alice@example.com", "password": "short"},
    )
    assert resp.status_code == 422  # Pydantic validation, before any DB/queue work


async def test_register_rejects_duplicate_email(client, arq_stub):
    await client.post("/auth/register", json=REGISTER)

    resp = await client.post("/auth/register", json=REGISTER)

    assert resp.status_code == 409


async def test_login_blocked_until_verified(client, arq_stub):
    await client.post("/auth/register", json=REGISTER)

    resp = await client.post("/auth/login", json=LOGIN)

    assert resp.status_code == 403  # correct password, but email not verified


async def test_verify_then_login_succeeds(client, db_session, arq_stub):
    await client.post("/auth/register", json=REGISTER)
    user = (
        await db_session.execute(select(User).where(User.email == REGISTER["email"]))
    ).scalar_one()

    verify = await client.get(f"/auth/verify?token={create_verification_token(user.id)}")
    assert verify.status_code == 200

    login = await client.post("/auth/login", json=LOGIN)
    assert login.status_code == 200
    assert login.json()["access_token"]


async def test_verify_rejects_bad_token(client):
    resp = await client.get("/auth/verify?token=not-a-real-token")

    assert resp.status_code == 400


async def test_login_rejects_wrong_password(client, arq_stub):
    await client.post("/auth/register", json=REGISTER)

    resp = await client.post(
        "/auth/login", json={"email": REGISTER["email"], "password": "wrongpassword"}
    )

    assert resp.status_code == 401


async def test_resend_verification_queues_email(client, arq_stub):
    await client.post("/auth/register", json=REGISTER)  # queues 1

    resp = await client.post(
        "/auth/resend-verification", json={"email": REGISTER["email"]}
    )

    assert resp.status_code == 200
    assert len(arq_stub.jobs) == 2  # register + resend


async def test_send_verification_email_task_delegates_to_email(monkeypatch):
    from app.core import email as email_module
    from app.modules.auth import tasks

    calls = []
    monkeypatch.setattr(
        email_module, "send_verification_email", lambda to, token: calls.append((to, token))
    )

    await tasks.send_verification_email({}, "x@example.com", "tok123")

    assert calls == [("x@example.com", "tok123")]


async def test_login_is_rate_limited(client):
    limiter.enabled = True  # re-enable just for this test (disabled globally in conftest)
    try:
        body = {"email": "nobody@example.com", "password": "wrongpassword"}
        statuses = [
            (await client.post("/auth/login", json=body)).status_code for _ in range(6)
        ]
    finally:
        limiter.enabled = False

    assert statuses[:5] == [401, 401, 401, 401, 401]
    assert statuses[5] == 429  # 6th trips the limiter
