import os

os.environ.update(
    DATABASE_URL="sqlite+aiosqlite:///:memory:",
    JWT_SECRET="x" * 40,
    LANGFUSE_PUBLIC_KEY="",
    LANGFUSE_SECRET_KEY="",
)

from collections.abc import AsyncIterator  # noqa: E402

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402
from sqlmodel import SQLModel  # noqa: E402

import vap.models  # noqa: E402, F401
from vap.core.config import get_settings  # noqa: E402
from vap.db.engine import make_engine, make_session_factory  # noqa: E402
from vap.main import create_app  # noqa: E402


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    app = create_app(get_settings())
    engine = make_engine(get_settings().database_url)
    # one shared in-memory connection so every session sees the same DB
    engine.sync_engine.pool = StaticPool(
        creator=engine.sync_engine.pool._creator,  # noqa: SLF001
    )
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    app.state.settings = get_settings()
    app.state.session_factory = make_session_factory(engine)
    app.state.langfuse = None
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        yield c
    await engine.dispose()


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = make_engine(get_settings().database_url)
    engine.sync_engine.pool = StaticPool(
        creator=engine.sync_engine.pool._creator,  # noqa: SLF001
    )
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    async with make_session_factory(engine)() as db_session:
        yield db_session
    await engine.dispose()
