---
type: Test suite
title: Test suite (auth flow)
description: Pytest setup with an in-memory SQLite database behind a StaticPool, and the end-to-end auth flow tests (tests/conftest.py, tests/test_auth_flow.py).
resource: tests/conftest.py
tags: [tests, pytest, sqlite, auth, httpx]
status: stable
---

# Test suite (auth flow)

## Purpose
Exercises the HTTP API end to end for auth and users, against an in-memory database, with no Postgres or Langfuse needed.

## Key behaviour / public API
- `tests/conftest.py` also clears `Settings.model_config["env_file"]` so a developer's `.env` never reaches tests, sets `RATE_LIMIT_ENABLED=false`, and resets the rate limiter between tests. `tests/test_auth_hardening.py` covers password whitespace, registration gate, rate limit, refresh race, password-change revocation, language validation and prod docs hiding.
- `tests/conftest.py`:
  - Sets `DATABASE_URL=sqlite+aiosqlite:///:memory:`, a 40-char `JWT_SECRET`, and empty Langfuse keys **before** importing app modules.
  - Fixture `client` (async): builds the app with `create_app`, creates an engine, and replaces its pool with `StaticPool` so all sessions share one connection. Runs `SQLModel.metadata.create_all`. Sets `app.state.session_factory` and `app.state.langfuse = None`. Yields an `httpx.AsyncClient` over `ASGITransport`.
- `tests/test_auth_flow.py` covers:
  - Register, login, `/users/me` (email lowercased).
  - Refresh rotation, and reuse detection: replaying a rotated-out refresh token returns 401 and revokes the new one.
  - Logout revokes the refresh token.
  - Duplicate email returns 409.
  - Wrong password and unknown user return identical 401 bodies.
  - Strict validation: extra field, short password, bad email, non-string name all return 422.
  - Access token cannot refresh; junk and refresh tokens are rejected as access tokens.
  - `PATCH /users/me` updates the name, and empty body returns 422; non-superuser gets 403 on `/users/{id}`.
  - `/health` returns `{"status": "ok", "tracing": "off"}` and sets `x-request-id`.

## Gotchas / decisions
- The StaticPool swap uses the private `pool._creator` attribute (suppressed with `noqa: SLF001`), so it can break on SQLAlchemy upgrades.
- SQLite is used, not Postgres, so Postgres-specific SQL and types are not exercised here.
- The schema comes from `create_all`, not Alembic, so migrations are not tested.
- Tests are async; the `client` fixture is a plain async fixture.

## Related
- [Config](/doc/feature/core_config.md)
- [Service: auth](/doc/feature/service_auth.md)
- [API routes: auth](/doc/feature/api_routes_auth.md)
- [API routes: users](/doc/feature/api_routes_users.md)
- [DB engine](/doc/feature/db_engine.md)
- [Docker and environment](/doc/feature/infra_docker_env.md)
