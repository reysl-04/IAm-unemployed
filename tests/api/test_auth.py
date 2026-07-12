from app.core.rate_limit import limiter

REGISTER = {"name": "Alice", "email": "alice@example.com", "password": "supersecret"}


async def test_register_returns_tokens(client):
    resp = await client.post("/auth/register", json=REGISTER)

    assert resp.status_code == 201
    body = resp.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["token_type"] == "bearer"


async def test_register_rejects_short_password(client):
    resp = await client.post(
        "/auth/register",
        json={"name": "Alice", "email": "alice@example.com", "password": "short"},
    )

    assert resp.status_code == 422  # Pydantic validation, before any DB work


async def test_register_rejects_duplicate_email(client):
    await client.post("/auth/register", json=REGISTER)

    resp = await client.post("/auth/register", json=REGISTER)

    assert resp.status_code == 409


async def test_login_returns_tokens(client):
    await client.post("/auth/register", json=REGISTER)

    resp = await client.post(
        "/auth/login",
        json={"email": REGISTER["email"], "password": REGISTER["password"]},
    )

    assert resp.status_code == 200
    assert resp.json()["access_token"]


async def test_login_rejects_wrong_password(client):
    await client.post("/auth/register", json=REGISTER)

    resp = await client.post(
        "/auth/login",
        json={"email": REGISTER["email"], "password": "wrongpassword"},
    )

    assert resp.status_code == 401


async def test_login_is_rate_limited(client):
    limiter.enabled = True  # re-enable just for this test (disabled globally in conftest)
    try:
        body = {"email": "nobody@example.com", "password": "wrongpassword"}
        statuses = [
            (await client.post("/auth/login", json=body)).status_code for _ in range(6)
        ]
    finally:
        limiter.enabled = False

    assert statuses[:5] == [401, 401, 401, 401, 401]  # first 5 reach the endpoint
    assert statuses[5] == 429  # 6th trips the limiter
