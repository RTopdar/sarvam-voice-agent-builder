"""Database engine and session factory (SQLAlchemy async; Postgres, with SQLite in some tests).
The app builds one engine at startup (main.py) and opens one session per request (api/deps.py)."""

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# seconds a request waits for a free pooled connection; a timeout becomes a 503
POOL_TIMEOUT_S = 10


def make_engine(url: str) -> AsyncEngine:
    """Create the async engine. Pooled connections are checked before use, so a dropped one is replaced."""
    # SQLite's test pools take no pool_timeout
    extra = {} if url.startswith("sqlite") else {"pool_timeout": POOL_TIMEOUT_S}
    return create_async_engine(url, pool_pre_ping=True, **extra)


def make_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Build the factory that opens sessions: `async with factory() as session`."""
    # async sessions cannot lazy-load, so loaded attributes must stay usable after commit()
    return async_sessionmaker(engine, expire_on_commit=False)


async def session_scope(
    factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """Yield one session from the factory. Not called anywhere in the app yet."""
    async with factory() as session:
        yield session
