---
type: Bundle Index
title: Voice Agent Platform architecture
description: OKF bundle indexing this project's modules, services, and scripts.
status: stable
---

# Voice Agent Platform — Architecture Bundle

OKF (Open Knowledge Format v0.2) bundle. Each file below is one concept document. Traverse via links, not by reading the repo's source tree directly, when answering "how does X work" questions.

## Overview

**Start here:**
- [Architecture Overview](/doc/feature/architecture_overview.md) — high-level system design

## Concepts

### Core
- [core_config](/doc/feature/core_config.md) — src/vap/core/config.py, validated settings
- [core_logging](/doc/feature/core_logging.md) — core/logging.py, structlog setup + redaction
- [core_security](/doc/feature/core_security.md) — core/security.py, password hashing + JWT
- [core_tracing](/doc/feature/core_tracing.md) — core/tracing.py, Langfuse init/shutdown

### Data
- [db_engine](/doc/feature/db_engine.md) — db/engine.py, async engine + sessions
- [models_base_enums](/doc/feature/models_base_enums.md) — models/base.py + enums.py
- [models_user_auth](/doc/feature/models_user_auth.md) — User, RefreshToken
- [models_agent](/doc/feature/models_agent.md) — Agent, AgentLink, AgentTool (unused)
- [models_connector](/doc/feature/models_connector.md) — Connector, Tool (unused)
- [models_conversation](/doc/feature/models_conversation.md) — Conversation, AgentRun, Message (unused)
- [models_citation](/doc/feature/models_citation.md) — Citation (unused)
- [migrations_alembic](/doc/feature/migrations_alembic.md) — Alembic setup + initial revision

### Application
- [schemas_user](/doc/feature/schemas_user.md) — strict pydantic payloads
- [repo_users](/doc/feature/repo_users.md) — user/refresh-token queries
- [service_auth](/doc/feature/service_auth.md) — register/login/refresh/logout
- [service_user](/doc/feature/service_user.md) — profile updates
- [api_deps](/doc/feature/api_deps.md) — session, settings, current user
- [api_middleware](/doc/feature/api_middleware.md) — request id, logs, Langfuse span
- [api_routes_auth](/doc/feature/api_routes_auth.md) — /api/v1/auth
- [api_routes_users](/doc/feature/api_routes_users.md) — /api/v1/users
- [app_main](/doc/feature/app_main.md) — create_app factory + /health

### Infra
- [infra_docker_env](/doc/feature/infra_docker_env.md) — docker-compose, .env, run steps
- [tests_suite](/doc/feature/tests_suite.md) — pytest suite

## Related

- [doc/index.md](/doc/index.md) — index of indexes for both `doc/` bundles
- [doc/bug/index.md](/doc/bug/index.md) — incident index (bug side of `doc/`)
- [IMPLEMENTATION_PLAN.md](/IMPLEMENTATION_PLAN.md) — narrative architecture + open decisions (kept in sync by the doc-sync agent)
