from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

POOL_TIMEOUT_S = 10


def make_engine(url: str) -> AsyncEngine:
    # SQLite's test pools take no pool_timeout
    extra = {} if url.startswith("sqlite") else {"pool_timeout": POOL_TIMEOUT_S}
    return create_async_engine(url, pool_pre_ping=True, **extra)


def make_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def session_scope(
    factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    async with factory() as session:
        yield session
