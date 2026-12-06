import os

os.environ.update(
    DATABASE_URL="sqlite+aiosqlite:///:memory:",
    JWT_SECRET="x" * 40,
    LANGFUSE_PUBLIC_KEY="",
    LANGFUSE_SECRET_KEY="",
    SARVAM_API_KEY="",  # env beats .env: tests never see a developer's real key
    RATE_LIMIT_ENABLED="false",  # tests that exercise the limiter turn it on
)

from collections.abc import AsyncIterator  # noqa: E402

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient, MockTransport, Response  # noqa: E402
from sqlalchemy import event  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402
from sqlmodel import SQLModel  # noqa: E402

import vap.models  # noqa: E402, F401
from vap.api import rate_limit  # noqa: E402
from vap.api.v1.admin_latency import get_probe_streamer  # noqa: E402
from vap.core.config import Settings, get_settings  # noqa: E402
from vap.core.security import hash_password  # noqa: E402
from vap.db.engine import make_engine, make_session_factory  # noqa: E402
from vap.main import create_app  # noqa: E402
from vap.models.user import User  # noqa: E402
from vap.services.model_catalog import ModelCatalog  # noqa: E402

Settings.model_config["env_file"] = None  # a developer's .env must never leak into tests

ADMIN_EMAIL = "admin@example.com"
USER_EMAIL = "member@example.com"
PASSWORD = "correct-horse-battery"  # noqa: S105


@pytest.fixture(autouse=True)
def _fresh_rate_limiter() -> None:
    rate_limit.reset()


@pytest.fixture
async def session_factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = make_engine(get_settings().database_url)
    # one shared in-memory connection so every session sees the same DB
    engine.sync_engine.pool = StaticPool(
        creator=engine.sync_engine.pool._creator,  # noqa: SLF001
    )

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_foreign_keys(dbapi_connection: object, _record: object) -> None:
        dbapi_connection.cursor().execute("PRAGMA foreign_keys=ON")  # type: ignore[attr-defined]

    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    yield make_session_factory(engine)
    await engine.dispose()


class NetworkGuardError(BaseException):
    """BaseException so the probe's `except Exception` cannot swallow it."""


def _guard_streamer() -> object:
    def blocked(_model_id: str, _prompt: str) -> object:
        raise NetworkGuardError("network streamer used in tests")

    return blocked


@pytest.fixture
async def client(session_factory: async_sessionmaker[AsyncSession]) -> AsyncIterator[AsyncClient]:
    app = create_app(get_settings())
    app.state.model_catalog = ModelCatalog(
        AsyncClient(transport=MockTransport(lambda _r: Response(500)))
    )
    app.state.settings = get_settings()
    app.state.session_factory = session_factory
    app.state.langfuse = None
    app.dependency_overrides[get_probe_streamer] = _guard_streamer  # tests override again
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        yield c


@pytest.fixture
async def session(session_factory: async_sessionmaker[AsyncSession]) -> AsyncIterator[AsyncSession]:
    async with session_factory() as db_session:
        yield db_session


async def _login_headers(client: AsyncClient, email: str) -> dict[str, str]:
    r = await client.post(
        "/api/v1/auth/login", data={"username": email, "password": PASSWORD}
    )
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
async def admin_headers(
    client: AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> dict[str, str]:
    async with session_factory() as db_session:
        db_session.add(
            User(email=ADMIN_EMAIL, hashed_password=hash_password(PASSWORD), is_superuser=True)
        )
        await db_session.commit()
    return await _login_headers(client, ADMIN_EMAIL)


@pytest.fixture
async def user_headers(client: AsyncClient) -> dict[str, str]:
    body = {"email": USER_EMAIL, "password": PASSWORD}
    assert (await client.post("/api/v1/auth/register", json=body)).status_code == 201
    return await _login_headers(client, USER_EMAIL)
