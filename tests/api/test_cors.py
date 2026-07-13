async def test_cors_allows_configured_origin(client):
    resp = await client.get("/jobs", headers={"Origin": "http://localhost:3000"})

    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"


async def test_cors_blocks_unknown_origin(client):
    resp = await client.get("/jobs", headers={"Origin": "http://evil.com"})

    assert "access-control-allow-origin" not in resp.headers
