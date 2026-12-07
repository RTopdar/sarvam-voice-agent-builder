from httpx import AsyncClient

CREDS = {"email": "Ada@Example.com", "password": "correct-horse-battery"}


async def _register_login(c: AsyncClient) -> dict:
    assert (await c.post("/api/v1/auth/register", json=CREDS)).status_code == 201
    r = await c.post(
        "/api/v1/auth/login", data={"username": "ada@example.com", "password": CREDS["password"]}
    )
    assert r.status_code == 200
    return r.json()


def _auth(tokens: dict) -> dict:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


async def test_full_flow(client: AsyncClient) -> None:
    tokens = await _register_login(client)
    me = await client.get("/api/v1/users/me", headers=_auth(tokens))
    assert me.json()["email"] == "ada@example.com"  # lowercased

    rotated = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert rotated.status_code == 200
    new = rotated.json()

    # replaying the rotated-out token fails AND revokes the new one (reuse detection)
    replay = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert replay.status_code == 401
    dead = await client.post("/api/v1/auth/refresh", json={"refresh_token": new["refresh_token"]})
    assert dead.status_code == 401


async def test_logout_revokes_refresh(client: AsyncClient) -> None:
    tokens = await _register_login(client)
    body = {"refresh_token": tokens["refresh_token"]}
    assert (await client.post("/api/v1/auth/logout", json=body)).status_code == 204
    assert (await client.post("/api/v1/auth/refresh", json=body)).status_code == 401


async def test_duplicate_email_409(client: AsyncClient) -> None:
    await _register_login(client)
    r = await client.post("/api/v1/auth/register", json={**CREDS, "email": "ada@example.com"})
    assert r.status_code == 409


async def test_bad_password_and_unknown_user_same_401(client: AsyncClient) -> None:
    await _register_login(client)
    a = await client.post(
        "/api/v1/auth/login", data={"username": "ada@example.com", "password": "nope-nope-nope"}
    )
    b = await client.post(
        "/api/v1/auth/login", data={"username": "ghost@example.com", "password": "nope-nope-nope"}
    )
    assert a.status_code == b.status_code == 401
    assert a.json()["detail"] == b.json()["detail"]


async def test_strict_validation(client: AsyncClient) -> None:
    for payload in (
        {**CREDS, "extra": 1},  # unknown field
        {**CREDS, "password": "short"},  # too short
        {**CREDS, "email": "not-an-email"},
        {**CREDS, "full_name": 123},  # no coercion
    ):
        assert (await client.post("/api/v1/auth/register", json=payload)).status_code == 422


async def test_access_token_cannot_refresh_and_garbage_rejected(client: AsyncClient) -> None:
    tokens = await _register_login(client)
    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert r.status_code == 401
    assert (await client.get("/api/v1/users/me", headers={"Authorization": "Bearer junk"})).status_code == 401
    # refresh token must not work as access token
    h = {"Authorization": f"Bearer {tokens['refresh_token']}"}
    assert (await client.get("/api/v1/users/me", headers=h)).status_code == 401


async def test_update_me_and_superuser_gate(client: AsyncClient) -> None:
    tokens = await _register_login(client)
    r = await client.patch("/api/v1/users/me", json={"full_name": "Ada L"}, headers=_auth(tokens))
    assert r.json()["full_name"] == "Ada L"
    assert (await client.patch("/api/v1/users/me", json={}, headers=_auth(tokens))).status_code == 422
    uid = r.json()["id"]
    assert (await client.get(f"/api/v1/users/{uid}", headers=_auth(tokens))).status_code == 403


async def test_health_and_request_id(client: AsyncClient) -> None:
    r = await client.get("/health")
    assert r.json() == {"status": "ok", "tracing": "off"}
    assert "x-request-id" in r.headers
