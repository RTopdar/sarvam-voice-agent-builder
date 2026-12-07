from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from vap.api import rate_limit
from vap.core import security
from vap.core.config import Settings, get_settings
from vap.main import create_app
from vap.models.user import RefreshToken, User
from vap.schemas.user import UserUpdate
from vap.services import auth_service
from vap.services.user_service import update_user

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
REFRESH = "/api/v1/auth/refresh"
PADDED = "  hunter22  "


def _settings(**overrides: object) -> Settings:
    return get_settings().model_copy(update=overrides)


async def test_password_whitespace_is_preserved(client: AsyncClient) -> None:
    body = {"email": "pad@example.com", "password": PADDED}
    assert (await client.post(REGISTER, json=body)).status_code == 201
    ok = await client.post(LOGIN, data={"username": "pad@example.com", "password": PADDED})
    assert ok.status_code == 200
    trimmed = await client.post(LOGIN, data={"username": "pad@example.com", "password": PADDED.strip()})
    assert trimmed.status_code == 401


async def test_patch_password_keeps_whitespace(client: AsyncClient) -> None:
    await client.post(REGISTER, json={"email": "pad@example.com", "password": "correct-horse-battery"})
    tokens = (
        await client.post(LOGIN, data={"username": "pad@example.com", "password": "correct-horse-battery"})
    ).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert (await client.patch("/api/v1/users/me", json={"password": PADDED}, headers=headers)).status_code == 200
    ok = await client.post(LOGIN, data={"username": "pad@example.com", "password": PADDED})
    assert ok.status_code == 200


async def test_password_change_revokes_refresh_tokens(client: AsyncClient) -> None:
    await client.post(REGISTER, json={"email": "a@example.com", "password": "correct-horse-battery"})
    tokens = (
        await client.post(LOGIN, data={"username": "a@example.com", "password": "correct-horse-battery"})
    ).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    r = await client.patch("/api/v1/users/me", json={"password": "another-long-password"}, headers=headers)
    assert r.status_code == 200
    assert (await client.post(REFRESH, json={"refresh_token": tokens["refresh_token"]})).status_code == 401


async def test_registration_disabled_403(client: AsyncClient) -> None:
    client._transport.app.state.settings = _settings(allow_registration=False)  # type: ignore[attr-defined]
    r = await client.post(REGISTER, json={"email": "a@example.com", "password": "correct-horse-battery"})
    assert r.status_code == 403


def test_registration_default_follows_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ALLOW_REGISTRATION", raising=False)
    monkeypatch.setenv("ENV", "prod")
    assert Settings().allow_registration is False
    monkeypatch.setenv("ENV", "dev")
    assert Settings().allow_registration is True
    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("ALLOW_REGISTRATION", "true")
    assert Settings().allow_registration is True


def test_placeholder_jwt_secret_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET", "change-me-to-32+-random-chars-use-openssl-rand-hex-32")
    with pytest.raises(ValidationError, match="placeholder"):
        Settings()


@pytest.mark.parametrize("path", [LOGIN, REGISTER])
async def test_auth_endpoints_rate_limited_429(client: AsyncClient, path: str) -> None:
    client._transport.app.state.settings = _settings(rate_limit_enabled=True)  # type: ignore[attr-defined]
    statuses = [
        (await client.post(path, data={"username": "x@example.com", "password": "wrong-password"})).status_code
        if path == LOGIN
        else (await client.post(path, json={"email": "bad", "password": "x"})).status_code
        for _ in range(11)
    ]
    assert statuses[:10].count(429) == 0
    assert statuses[10] == 429


async def test_refresh_rate_limited_above_login_limit(client: AsyncClient) -> None:
    client._transport.app.state.settings = _settings(rate_limit_enabled=True)  # type: ignore[attr-defined]
    statuses = [
        (await client.post(REFRESH, json={"refresh_token": "junk"})).status_code
        for _ in range(rate_limit.REFRESH_MAX_HITS + 1)
    ]
    assert rate_limit.REFRESH_MAX_HITS > rate_limit.MAX_HITS
    assert set(statuses[:-1]) == {401}
    assert statuses[-1] == 429


async def test_refresh_race_loser_is_rejected_and_family_revoked(
    client: AsyncClient,
    session: AsyncSession,
    session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await client.post(REGISTER, json={"email": "a@example.com", "password": "correct-horse-battery"})
    first = (
        await client.post(LOGIN, data={"username": "a@example.com", "password": "correct-horse-battery"})
    ).json()
    claims = security.decode_token(get_settings(), first["refresh_token"], "refresh")
    # what a concurrent request would have read just before the winner committed
    stale = RefreshToken(
        id=claims.jti,
        user_id=claims.sub,
        token_hash=security.hash_token(first["refresh_token"]),
        expires_at=datetime.now(UTC) + timedelta(days=1),
        revoked_at=None,
    )
    winner = (await client.post(REFRESH, json={"refresh_token": first["refresh_token"]})).json()

    async def stale_read(_session: AsyncSession, _jti: object) -> RefreshToken:
        return stale

    monkeypatch.setattr(auth_service.repo, "get_refresh_token", stale_read)
    with pytest.raises(auth_service.AuthError):
        await auth_service.refresh(session, get_settings(), first["refresh_token"])
    monkeypatch.undo()
    assert (await client.post(REFRESH, json={"refresh_token": winner["refresh_token"]})).status_code == 401


async def test_language_codes_validated(client: AsyncClient, admin_headers: dict[str, str]) -> None:
    r = await client.patch("/api/v1/users/me", json={"preferred_language": "xx-YY"}, headers=admin_headers)
    assert r.status_code == 422
    r = await client.patch("/api/v1/users/me", json={"preferred_language": "hi-IN"}, headers=admin_headers)
    assert r.status_code == 200
    r = await client.post(
        "/api/v1/admin/apps", json={"name": "A", "slug": "aa", "default_language": "xx"}, headers=admin_headers
    )
    assert r.status_code == 422


@pytest.mark.parametrize(("env", "expected"), [("prod", 404), ("dev", 200)])
async def test_docs_hidden_in_prod(env: str, expected: int) -> None:
    app = create_app(_settings(env=env))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        assert (await c.get("/docs")).status_code == expected
        assert (await c.get("/openapi.json")).status_code == expected


async def test_rate_limit_sweeps_idle_keys(client: AsyncClient) -> None:
    client._transport.app.state.settings = _settings(rate_limit_enabled=True)  # type: ignore[attr-defined]
    for i in range(rate_limit.SWEEP_ABOVE + 5):
        rate_limit._hits[f"/old|10.0.{i}"].append(-1000.0)  # noqa: SLF001
    await client.post(LOGIN, data={"username": "x@example.com", "password": "wrong-password"})
    assert len(rate_limit._hits) == 1  # noqa: SLF001


async def test_password_change_commits_once(session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    user = User(email="p@example.com", hashed_password="x")  # noqa: S106
    session.add(user)
    await session.commit()
    commits: list[int] = []
    real_commit = session.commit

    async def counting() -> None:
        commits.append(1)
        await real_commit()

    monkeypatch.setattr(session, "commit", counting)
    await update_user(session, user, UserUpdate(password="another-long-password"))  # noqa: S106
    assert len(commits) == 1
