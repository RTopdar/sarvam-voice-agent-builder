from vap.db.engine import make_engine


def test_postgres_engine_has_prepping_and_pool_timeout() -> None:
    engine = make_engine("postgresql+asyncpg://u:p@localhost/db")
    assert engine.pool._pre_ping is True  # noqa: SLF001
    assert engine.pool._timeout == 10  # noqa: SLF001  # type: ignore[attr-defined]


def test_sqlite_engine_still_builds() -> None:
    assert make_engine("sqlite+aiosqlite:///:memory:").pool._pre_ping is True  # noqa: SLF001
