---
type: Module
title: Database engine and session factory
description: Builds the async SQLAlchemy engine and session factory, and yields sessions for request-scoped use.
resource: src/vap/db/engine.py
tags: [database, sqlalchemy, async, session]
status: stable
---

# Database engine and session factory

## Purpose

Thin wrapper over SQLAlchemy async APIs. Three helpers:

| Function | Behaviour |
|---|---|
| `make_engine(url)` | `create_async_engine(url, pool_pre_ping=True)` |
| `make_session_factory(engine)` | `async_sessionmaker(engine, expire_on_commit=False)` |
| `session_scope(factory)` | Async generator: opens a session and yields it |

## Key constraints

- Engine uses `pool_pre_ping=True`, so stale pooled connections are checked before use.
- Sessions do not expire ORM attributes on commit, so loaded objects stay readable after `commit()`.
- `session_scope` is an async generator, not a context manager. It is meant to be consumed as a FastAPI-style dependency (`yield`), not used with `async with`.

## Gotchas and decisions

- `session_scope` does not commit or roll back. Callers own transaction boundaries; the `async with factory()` block only closes the session.
- The engine is not created here. Whoever calls `make_engine` owns its lifecycle (disposal at shutdown).
- Alembic does not use these helpers. `migrations/env.py` builds its own engine from `get_settings().database_url`.

## Related

- [Architecture overview](/doc/feature/architecture_overview.md)
- [Config](/doc/feature/core_config.md)
- [API dependencies](/doc/feature/api_deps.md)
- [Alembic migrations](/doc/feature/migrations_alembic.md)
