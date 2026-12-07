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
- [core_constants](/doc/feature/core_constants.md) — DEFAULT_MODEL and latency probe constants
- [core_retry](/doc/feature/core_retry.md) — db_retry policy: whole-transaction owners only, rollback before retry
- [core_sarvam_langs](/doc/feature/core_sarvam_langs.md) — supported language codes
- [core_sarvam_voices](/doc/feature/core_sarvam_voices.md) — TTS speakers per model and language, voices dropdown
- [voice_providers](/doc/feature/voice_providers.md) — STT/TTS protocols, Sarvam adapters, stubs, sentence chunker

### Data
- [db_engine](/doc/feature/db_engine.md) — db/engine.py, async engine + sessions
- [models_base_enums](/doc/feature/models_base_enums.md) — models/base.py + enums.py
- [models_user_auth](/doc/feature/models_user_auth.md) — User, RefreshToken
- [models_app](/doc/feature/models_app.md) — App (orchestrator pointer, no FK)
- [models_agent](/doc/feature/models_agent.md) — Agent, AgentTool (AgentLink removed)
- [models_prompt_template](/doc/feature/models_prompt_template.md) — PromptTemplate (lives in agent.py)
- [models_price](/doc/feature/models_price.md) — INR price rows with date windows
- [models_latency](/doc/feature/models_latency.md) — LatencySample
- [models_connector](/doc/feature/models_connector.md) — Connector, Tool (unused)
- [models_conversation](/doc/feature/models_conversation.md) — Conversation, AgentRun (turn), Message
- [models_ledger](/doc/feature/models_ledger.md) — HandoffEvent, UsageEvent, ToolCall
- [models_citation](/doc/feature/models_citation.md) — Citation (unused)
- [migrations_alembic](/doc/feature/migrations_alembic.md) — Alembic setup + revision chain
- [seed_prices](/doc/feature/seed_prices.md) — default Sarvam price rows
- [seed_demo](/doc/feature/seed_demo.md) — once-only demo app, agents and templates
- [cli_admin_commands](/doc/feature/cli_admin_commands.md) — create-admin, seed-prices, seed-demo

### Application
- [prompts_platform](/doc/feature/prompts_platform.md) — code-owned platform prompt rules
- [schemas_user](/doc/feature/schemas_user.md) — strict pydantic payloads
- [schemas_agent](/doc/feature/schemas_agent.md) — agent payloads
- [schemas_app](/doc/feature/schemas_app.md) — app payloads
- [schemas_template](/doc/feature/schemas_template.md) — template payloads
- [schemas_price](/doc/feature/schemas_price.md) — price payloads
- [schemas_prompt](/doc/feature/schemas_prompt.md) — prompt preview payloads
- [schemas_latency](/doc/feature/schemas_latency.md) — latency payloads
- [schemas_models_catalog](/doc/feature/schemas_models_catalog.md) — model option payloads
- [schemas_sarvam_config](/doc/feature/schemas_sarvam_config.md) — Sarvam model params and voice validation
- [repo_users](/doc/feature/repo_users.md) — user/refresh-token queries
- [repo_apps](/doc/feature/repo_apps.md) — app queries
- [repo_agents](/doc/feature/repo_agents.md) — agent queries and orchestrator lock
- [repo_templates](/doc/feature/repo_templates.md) — template queries
- [repo_prices](/doc/feature/repo_prices.md) — price queries
- [repo_latency](/doc/feature/repo_latency.md) — latency sample queries
- [repo_conversations](/doc/feature/repo_conversations.md) — conversation, message and turn-bundle queries
- [service_auth](/doc/feature/service_auth.md) — register/login/refresh/logout
- [service_user](/doc/feature/service_user.md) — profile updates
- [service_app](/doc/feature/service_app.md) — app CRUD
- [service_agent](/doc/feature/service_agent.md) — agent CRUD, orchestrator switch, versioning
- [service_template](/doc/feature/service_template.md) — template CRUD
- [service_price](/doc/feature/service_price.md) — price CRUD and active windows
- [service_prompt](/doc/feature/service_prompt.md) — prompt layers and tiktoken meter
- [service_model_catalog](/doc/feature/service_model_catalog.md) — Sarvam model list, cache, price join
- [service_latency](/doc/feature/service_latency.md) — percentiles and stats
- [service_runtime_prompt](/doc/feature/service_runtime_prompt.md) — per-call prompt layering, department roster, history window
- [runtime_handoff_tools](/doc/feature/runtime_handoff_tools.md) — transfer_to tool, guarded idempotent tools, call limits
- [runtime_llm_turn](/doc/feature/runtime_llm_turn.md) — streamed LLM turn: reasoning split, usage, handoff detection
- [voice_audio_in](/doc/feature/voice_audio_in.md) — VAD-gated STT relay: lazy connect, buffering, one reconnect
- [runtime_pipeline](/doc/feature/runtime_pipeline.md) — per-turn pipeline: LLM to TTS, handoff, ledger, latency, tracing
- [runtime_call_session](/doc/feature/runtime_call_session.md) — call lifecycle: greeting, barge-in, max-duration and idle limits
- [api_ws_conversations](/doc/feature/api_ws_conversations.md) — voice WebSocket: first-message auth, close codes, call limits
- [web_call_client](/doc/feature/web_call_client.md) — browser mic capture, PCM player, call socket, state machine, transcript reducer
- [web_talk_page](/doc/feature/web_talk_page.md) — "Talk to an agent" page: picker, live transcript, status line, latency chips
- [api_conversations](/doc/feature/api_conversations.md) — conversation history read API, user and admin
- [infra_voice_checks](/doc/feature/infra_voice_checks.md) — voice e2e test, WebSocket smoke step, capped live-check runner
- [service_ledger](/doc/feature/service_ledger.md) — INR cost computation and usage ledger
- [service_latency_probe](/doc/feature/service_latency_probe.md) — streamed TTFT probes
- [api_deps](/doc/feature/api_deps.md) — session, settings, current user
- [api_middleware](/doc/feature/api_middleware.md) — request id, logs, Langfuse span
- [api_routes_auth](/doc/feature/api_routes_auth.md) — /api/v1/auth
- [api_rate_limit](/doc/feature/api_rate_limit.md) — per-IP limit on login/register
- [api_routes_users](/doc/feature/api_routes_users.md) — /api/v1/users
- [api_routes_admin](/doc/feature/api_routes_admin.md) — /api/v1/admin (superuser only)
- [app_main](/doc/feature/app_main.md) — create_app factory + /health

### Web admin UI (`web/src/`)
- [web_auth_store](/doc/feature/web_auth_store.md) — store, RTK base API, login, admin guard, layout and routes
- [web_design_system](/doc/feature/web_design_system.md) — theme, CSS tokens, chart palette, shared components
- [web_app_shell](/doc/feature/web_app_shell.md) — sidebar, top bar, theme toggle
- [web_command_palette](/doc/feature/web_command_palette.md) — Ctrl/Cmd+K navigation and create commands
- [web_apps](/doc/feature/web_apps.md) — apps list and detail
- [web_agents](/doc/feature/web_agents.md) — agent editor and its sections
- [web_models](/doc/feature/web_models.md) — model picker
- [web_prompt_meter](/doc/feature/web_prompt_meter.md) — live token meter
- [web_templates](/doc/feature/web_templates.md) — prompt templates
- [web_prices](/doc/feature/web_prices.md) — price table
- [web_latency](/doc/feature/web_latency.md) — latency dashboard and probe dialog
- [web_conversations](/doc/feature/web_conversations.md) — conversation list/detail, health summary and response-gap card

### Infra and scripts
- [infra_docker_env](/doc/feature/infra_docker_env.md) — docker-compose, .env, run steps
- [script_dev](/doc/feature/script_dev.md) — scripts/dev.sh
- [script_test](/doc/feature/script_test.md) — scripts/test.sh
- [script_smoke](/doc/feature/script_smoke.md) — scripts/smoke.py
- [script_live_check_sarvam](/doc/feature/script_live_check_sarvam.md) — scripts/live_check_sarvam.py (opt-in live Sarvam check)
- [infra_ci](/doc/feature/infra_ci.md) — GitHub Actions CI
- [script_check_line_cap](/doc/feature/script_check_line_cap.md) — scripts/check_line_cap.sh
- [makefile_targets](/doc/feature/makefile_targets.md) — Makefile
- [tests_suite](/doc/feature/tests_suite.md) — pytest suite

## Related

- [doc/index.md](/doc/index.md) — index of indexes for both `doc/` bundles
- [doc/bug/index.md](/doc/bug/index.md) — incident index (bug side of `doc/`)
- [IMPLEMENTATION_PLAN.md](/IMPLEMENTATION_PLAN.md) — narrative architecture + open decisions (kept in sync by the doc-sync agent)
