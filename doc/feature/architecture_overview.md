---
type: Architecture Overview
title: Architecture Overview
description: High-level layout of the Voice Agent Platform base app and how requests flow through it.
resource: src/vap/main.py
tags: [architecture, overview]
status: stable
---

# Architecture Overview

FastAPI async app (`src/vap`), Postgres via SQLModel + Alembic, structlog logging, Langfuse request tracing. Base app only: auth + schemas. Agent runtime, connectors, citations, voice are planned (see [IMPLEMENTATION_PLAN.md](/IMPLEMENTATION_PLAN.md)).

## Request flow

`RequestContextMiddleware` ([api_middleware](/doc/feature/api_middleware.md)) → route ([auth](/doc/feature/api_routes_auth.md) / [users](/doc/feature/api_routes_users.md)) → [deps](/doc/feature/api_deps.md) (session, current user) → [service](/doc/feature/service_auth.md) → [repository](/doc/feature/repo_users.md) → [models](/doc/feature/models_user_auth.md).

## Layers

| Layer | Path | Doc |
|---|---|---|
| App factory | `main.py` | [app_main](/doc/feature/app_main.md) |
| Core | `core/` | [config](/doc/feature/core_config.md), [logging](/doc/feature/core_logging.md), [security](/doc/feature/core_security.md), [tracing](/doc/feature/core_tracing.md) |
| DB | `db/`, `migrations/` | [db_engine](/doc/feature/db_engine.md), [migrations_alembic](/doc/feature/migrations_alembic.md) |
| Models | `models/` | [base/enums](/doc/feature/models_base_enums.md), [user/auth](/doc/feature/models_user_auth.md), [agent](/doc/feature/models_agent.md), [connector](/doc/feature/models_connector.md), [conversation](/doc/feature/models_conversation.md), [citation](/doc/feature/models_citation.md) |
| Schemas | `schemas/` | [schemas_user](/doc/feature/schemas_user.md) |
| Infra / tests | compose, `.env`, `tests/` | [infra_docker_env](/doc/feature/infra_docker_env.md), [tests_suite](/doc/feature/tests_suite.md) |

## Related

- [IMPLEMENTATION_PLAN.md](/IMPLEMENTATION_PLAN.md)
- [doc/feature/index.md](/doc/feature/index.md)
