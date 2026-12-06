---
type: Infrastructure
title: Docker and environment setup
description: Local Postgres via docker-compose on port 5436, .env.example variables, and reuse of an existing local Langfuse on :3000 (docker-compose.yml, .env.example, README.md).
resource: docker-compose.yml
tags: [docker, postgres, environment, langfuse, setup]
status: stable
---

# Docker and environment setup

## Purpose
Brings up the app's own database locally and documents the environment variables the app needs.

## Key behaviour / public API
- `docker-compose.yml` defines one service, `postgres` (image `postgres:17`):
  - Credentials `vap` / `vap`, database `vap`.
  - Published as `127.0.0.1:5436 -> 5432`, so it is reachable on the host only at port 5436.
  - Named volume `vap_pg`. Healthcheck with `pg_isready -U vap`.
- Langfuse is **not** bundled. The compose file says it runs separately; the README points `LANGFUSE_HOST` at an existing instance (default `http://localhost:3000`).
- `.env.example` variables:
  - `ENV` (dev|prod), `LOG_LEVEL`, `DATABASE_URL` (`postgresql+asyncpg://vap:vap@localhost:5436/vap`), `JWT_SECRET` (placeholder; use 32+ chars), `ACCESS_TOKEN_TTL_MIN`, `REFRESH_TOKEN_TTL_DAYS`.
  - `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`. Empty keys disable tracing.
- README flow: `uv sync`, `docker compose up -d postgres`, copy `.env.example` to `.env`, `uv run alembic upgrade head`, run uvicorn with the app factory, then pytest, ruff and pyright.

## Gotchas / decisions
- Port 5436 is used so the app's Postgres does not collide with other local Postgres instances on 5432.
- The `JWT_SECRET` value in `.env.example` is a placeholder, not a usable secret. Settings only enforces a minimum length of 32.
- The Postgres password is hard-coded in compose and is for local development only.
- Migrations are not run by compose; run `alembic upgrade head` manually.

## Related
- [Config](/doc/feature/core_config.md)
- [Tracing](/doc/feature/core_tracing.md)
- [DB engine](/doc/feature/db_engine.md)
- [Migrations (Alembic)](/doc/feature/migrations_alembic.md)
- [Tests suite](/doc/feature/tests_suite.md)
