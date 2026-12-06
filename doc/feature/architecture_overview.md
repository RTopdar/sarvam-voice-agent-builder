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
| Models | `models/` | [base/enums](/doc/feature/models_base_enums.md), [user/auth](/doc/feature/models_user_auth.md), [app](/doc/feature/models_app.md), [agent](/doc/feature/models_agent.md), [prompt template](/doc/feature/models_prompt_template.md), [price](/doc/feature/models_price.md), [latency](/doc/feature/models_latency.md), [connector](/doc/feature/models_connector.md), [conversation](/doc/feature/models_conversation.md), [citation](/doc/feature/models_citation.md) |
| Prompts | `prompts/` | [platform rules](/doc/feature/prompts_platform.md) |
| Services | `services/` | [auth](/doc/feature/service_auth.md), [user](/doc/feature/service_user.md), [app](/doc/feature/service_app.md), [agent](/doc/feature/service_agent.md), [template](/doc/feature/service_template.md), [price](/doc/feature/service_price.md), [prompt](/doc/feature/service_prompt.md), [model catalog](/doc/feature/service_model_catalog.md), [latency](/doc/feature/service_latency.md), [latency probe](/doc/feature/service_latency_probe.md) |
| Repositories | `repositories/` | [users](/doc/feature/repo_users.md), [apps](/doc/feature/repo_apps.md), [agents](/doc/feature/repo_agents.md), [templates](/doc/feature/repo_templates.md), [prices](/doc/feature/repo_prices.md), [latency](/doc/feature/repo_latency.md) |
| Schemas | `schemas/` | [user](/doc/feature/schemas_user.md), [agent](/doc/feature/schemas_agent.md), [app](/doc/feature/schemas_app.md), [template](/doc/feature/schemas_template.md), [price](/doc/feature/schemas_price.md), [prompt](/doc/feature/schemas_prompt.md), [latency](/doc/feature/schemas_latency.md), [models catalog](/doc/feature/schemas_models_catalog.md), [sarvam config](/doc/feature/schemas_sarvam_config.md) |
| Admin API | `api/v1/admin*.py` | [admin routes](/doc/feature/api_routes_admin.md) |
| Core extras / seed / CLI | `core/`, `seed/`, `cli.py` | [constants](/doc/feature/core_constants.md), [sarvam languages](/doc/feature/core_sarvam_langs.md), [price seed](/doc/feature/seed_prices.md), [CLI](/doc/feature/cli_admin_commands.md) |
| Web admin UI | `web/src/` | [auth/store](/doc/feature/web_auth_store.md), [apps](/doc/feature/web_apps.md), [agents](/doc/feature/web_agents.md), [models](/doc/feature/web_models.md), [prompt meter](/doc/feature/web_prompt_meter.md), [templates](/doc/feature/web_templates.md), [prices](/doc/feature/web_prices.md), [latency](/doc/feature/web_latency.md) |
| Scripts | `scripts/`, `Makefile` | [dev](/doc/feature/script_dev.md), [test](/doc/feature/script_test.md), [smoke](/doc/feature/script_smoke.md), [line cap](/doc/feature/script_check_line_cap.md), [make](/doc/feature/makefile_targets.md) |
| Infra / tests | compose, `.env`, `tests/` | [infra_docker_env](/doc/feature/infra_docker_env.md), [tests_suite](/doc/feature/tests_suite.md) |

## Related

- [IMPLEMENTATION_PLAN.md](/IMPLEMENTATION_PLAN.md)
- [doc/feature/index.md](/doc/feature/index.md)
