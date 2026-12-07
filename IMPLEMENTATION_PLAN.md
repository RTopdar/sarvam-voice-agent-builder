# Implementation Plan — Voice Agent Platform

Narrative architecture and open decisions. Kept in sync with the codebase by the doc-sync flow (AGENTS.md rule #4). Drift between this file and the code is a bug.

Records what is built, plus the planned work condensed below. Concept-level detail lives in the [doc/feature/ bundle](doc/feature/index.md).

## Status

Active dev on branch `feat/admin-foundation`. **Plan 1 (admin foundation) is built**: admin API (apps, agents, templates, prices, prompt preview, model catalog, latency), prompt composition with a tiktoken meter, price seed, CLI admin commands, latency probes, and the React admin UI in `web/`. Remaining in plan 1: final docs/README/branch review. Not built: conversation runtime, handoff, voice (STT/TTS/WebSocket), dashboards and estimator, connectors, citations. Speech/LLM provider calls are limited to Sarvam chat (`ChatSarvam`) for latency probes and the public model list; provider code stays behind interfaces.

## Components

- **core/** — [config](doc/feature/core_config.md), [logging](doc/feature/core_logging.md), [security](doc/feature/core_security.md), [tracing](doc/feature/core_tracing.md), [constants](doc/feature/core_constants.md), [sarvam languages](doc/feature/core_sarvam_langs.md)
- **db/** — async engine + session factory ([db_engine](doc/feature/db_engine.md))
- **models/** — 17 SQLModel tables: `user`, `refresh_token`, `app`, `agent`, `agent_tool`, `prompt_template` (in `agent.py`), `price`, `latency_sample`, plus `conversation`, `agent_run` (the turn), `message`, `handoff_event`, `usage_event`, `tool_call` (voice-runtime data model and ₹ ledger, not yet written by a runtime; [conversation](doc/feature/models_conversation.md), [ledger](doc/feature/models_ledger.md)) and unused `tool`, `connector`, `citation` ([base/enums](doc/feature/models_base_enums.md), [user/auth](doc/feature/models_user_auth.md), [app](doc/feature/models_app.md), [agent](doc/feature/models_agent.md), [prompt template](doc/feature/models_prompt_template.md), [price](doc/feature/models_price.md), [latency](doc/feature/models_latency.md))
- **prompts/** — code-owned platform rules appended to every prompt ([platform](doc/feature/prompts_platform.md))
- **schemas/** — strict pydantic payloads: [user](doc/feature/schemas_user.md), [agent](doc/feature/schemas_agent.md), [app](doc/feature/schemas_app.md), [template](doc/feature/schemas_template.md), [price](doc/feature/schemas_price.md), [prompt](doc/feature/schemas_prompt.md), [latency](doc/feature/schemas_latency.md), [models catalog](doc/feature/schemas_models_catalog.md), [Sarvam config](doc/feature/schemas_sarvam_config.md)
- **repositories/** — pure DB access: [users](doc/feature/repo_users.md), [apps](doc/feature/repo_apps.md), [agents](doc/feature/repo_agents.md), [templates](doc/feature/repo_templates.md), [prices](doc/feature/repo_prices.md), [latency](doc/feature/repo_latency.md)
- **services/** — business rules: [auth](doc/feature/service_auth.md), [user](doc/feature/service_user.md), [app](doc/feature/service_app.md), [agent](doc/feature/service_agent.md), [template](doc/feature/service_template.md), [price](doc/feature/service_price.md), [prompt](doc/feature/service_prompt.md), [model catalog](doc/feature/service_model_catalog.md), [latency](doc/feature/service_latency.md), [latency probe](doc/feature/service_latency_probe.md)
- **seed/ and cli** — default Sarvam price rows ([seed_prices](doc/feature/seed_prices.md)); `create-admin` and `seed-prices` commands ([cli](doc/feature/cli_admin_commands.md))
- **api/** — deps, middleware, `/api/v1/auth`, `/api/v1/users`, `/api/v1/admin/*` (superuser only), `/health` ([app_main](doc/feature/app_main.md), [admin routes](doc/feature/api_routes_admin.md))
- **web/** — React admin UI, grouped by feature: [auth/store/shell](doc/feature/web_auth_store.md), [apps](doc/feature/web_apps.md), [agents](doc/feature/web_agents.md), [models](doc/feature/web_models.md), [prompt meter](doc/feature/web_prompt_meter.md), [templates](doc/feature/web_templates.md), [prices](doc/feature/web_prices.md), [latency](doc/feature/web_latency.md), [conversations and response-gap view](doc/feature/web_conversations.md)
- **scripts/ and Makefile** — [dev](doc/feature/script_dev.md), [test](doc/feature/script_test.md), [smoke](doc/feature/script_smoke.md), [line cap](doc/feature/script_check_line_cap.md), [make targets](doc/feature/makefile_targets.md)
- **migrations/** — Alembic chain of seven revisions, head `9a2ee7347a0e` ([migrations_alembic](doc/feature/migrations_alembic.md))
- **tests/** — auth flow on in-memory SQLite ([tests_suite](doc/feature/tests_suite.md)), plus admin authz, agents, latency, model catalog and Sarvam config tests

## Architecture

- Layering `api → services → repositories → models`; API never touches the DB directly.
- App factory `create_app()`; settings, engine, session factory and Langfuse client live on `app.state` (tests swap them).
- Auth: HS256 JWT access (15 min) + refresh (7 d). Refresh stored as SHA-256 hash, rotated on use; replay of a rotated token revokes all of the user's refresh tokens. Login timing equalised with a dummy hash.
- Roles: admin is `User.is_superuser` (no role table). The whole `/api/v1/admin` router is gated by `require_superuser`. Admins see all apps and agents; end-user data stays filtered by `user_id` (AGENTS.md section 7, rule 5). One deployment = one client, no tenant column.
- App → one orchestrator → department agents, all within one app; agents are never shared across apps. The orchestrator is enforced by a partial unique index (one active orchestrator per app). `App.orchestrator_agent_id` has no FK, to avoid an app/agent cycle; the service validates it.
- Handoff rules are derived, not stored: orchestrator may hand off to any active department agent of its app; department agents hand back to the orchestrator only (hub-and-spoke). `AgentLink` and its cycle check were removed.
- Prompt templates are snapshots: creating an agent from a template copies the text and records `source_template_id` (`ON DELETE SET NULL`). Later template edits never change live agents. Agents bump `version` only when a `VERSIONED_FIELDS` value (instructions, tone, model_name, model_params, languages, voice) actually changes.
- Sarvam-shaped validation: agent `model_params` (temperature, top_p, max_tokens, reasoning_effort) and `voice` (`bulbul:v4-flash` or `bulbul:v3`, speaker pattern per model) are checked at the API. Model catalog comes from the public `GET /v2/models` (no auth), cached with a lock, filtered to chat models that support tools; models without a price show "price unknown".
- Prices: INR, Decimal(18,8), dated windows (`effective_from`/`effective_to`), seeded from the Sarvam pricing page (2026-12-06, ex-GST). No Sarvam pricing API exists, so costs are computed and labelled as such.
- DB retry (`core/retry.db_retry`): applied only where a function owns the whole transaction (service reads, idempotent updates, auth lookup). Repositories never retry, because the retry rolls the session back.
- Prompt meter: prompt layers (app instruction, agent instructions, tone, platform rules) are counted with tiktoken; `warm_encoder()` runs in the app lifespan (bounded by a 10 s timeout) so the first request does not download the encoder; if the warm-up fails, requests return 503 "Tokenizer unavailable" only if the load fails again or the lock/thread wait times out.
- Latency: `latency_sample` rows from probes (sequential, one probe at a time process-wide, token cap 1024 so reasoning models finish). Stats use nearest-rank percentiles; p90 is the headline, and the `e2e` stage splits first-input and later-turn gaps; the later-turn p90 is flagged against `response_gap_budget_ms` (default 1000).
- Strictness: every API payload derives `StrictModel` (extra=forbid, strict, trimmed); settings validated at boot (`JWT_SECRET` ≥ 32 chars).
- Observability: structlog (JSON in prod, console in dev, secret-key redaction, per-request contextvars). Langfuse span per request with `langfuse_trace_id` in logs; tracing disabled when keys are empty.
- Secrets never in config JSON, logs or API responses; probe errors are logged by exception class only.
- Infra: Postgres via docker-compose on host port **5436** (5432–5435 taken locally). Langfuse is the pre-existing local instance on :3000, not bundled.
- Schema changes only via Alembic; SQLite is for tests only.
- uuid7 ids (`uuid_utils`), tz-aware timestamps.
- Line cap: 500 lines per source file (AGENTS.md section 5), enforced by `scripts/check_line_cap.sh` inside `scripts/test.sh`.
- `Citation.metadata` renamed `source_metadata` (reserved attribute in SQLAlchemy).

## Planned (not built)

Source of truth for the design: `docs/superpowers/specs/2026-12-06-voice-agent-builder-design.md`. Plans: `docs/superpowers/plans/` (plan 1 is `2026-12-06-admin-foundation.md`).

Product: a BPO-facing platform. **App** → one **orchestrator** agent → **department** agents (owned by one app, no sharing). Admin (`is_superuser`) builds apps/agents/templates and sees prices and costs; end users talk to an app by voice. Cost/token/latency observability is the priority.

Framework rules: LangChain only (`create_agent` + middleware via `langchain-sarvam`), no custom LangGraph graphs. Voice transport is WebSocket only. Handoff (not agent-as-tool): orchestrator calls platform tool `transfer_to(target, issue_summary, announcement)` (`return_direct`), hub-and-spoke, incoming agent must open with a confirmation of the received summary (code-owned platform rule, already in [platform rules](doc/feature/prompts_platform.md) as text only; no runtime yet).

1. **Conversation runtime** — platform rule to read back digit sequences and confirm them before acting, per-turn `create_agent` from the active agent, handoff + `HandoffEvent`, `UsageEvent` ledger, reasoning stripped (only `content` reaches TTS), tool-call limits and idempotent tool wrapper, Langfuse session/turn spans. Conversation tables exist but are unused.
2. **Voice** — telephony-grade STT evaluation harness (8 kHz μ-law degradation, noise, code-mixed speech, WER + digit accuracy; spec §8c), response-gap (`e2e`, p90, 1 s budget) and end-of-speech (`eos`) latency recording, WebSocket endpoint, server-side Silero VAD (`pysilero-vad`) gating audio to Sarvam realtime STT, TTS streaming (`bulbul:v4-flash`), barge-in, end-user browser page. Provider protocols, Sarvam STT/TTS adapters, stubs and sentence chunker: [voice_providers](/doc/feature/voice_providers.md). VAD-gated STT relay with reconnect: [voice_audio_in](/doc/feature/voice_audio_in.md).
3. **Dashboards + estimator** — cost/token/latency per conversation/agent/app, prompt-layer split, estimator calibrated from the ledger.
4. **Later** — tools/connectors, telephony/IVR + phone-number→app mapping, citations, hardening (shared-store rate limits beyond the in-memory per-IP limit on login/register, retention/deletion).

## Open Decisions

- **RESOLVED:** Sarvam realtime STT does emit partial transcripts. Verified from the SDK and docs, not against the live API (schema recorded in the spec). Live confirmation still pending for plan 2.
- **RESOLVED (live-verified 2026-12-06):** `ChatSarvam` streaming emits usage by default on a trailing empty-content chunk; do NOT pass `stream_options` (the Sarvam SDK rejects it). The latency probe reads it, so `tokens_per_s` is real (conversations model ~418 tok/s, `sarvam-105b` ~254 tok/s in one dev-machine run).
- Still unverified Sarvam facts: raw `usage` cached/reasoning token fields via `langchain-sarvam`; realtime STT billing basis (audio sent vs speech only); realtime STT connect latency vs keep-alive.
- Real Langfuse keys not yet configured; trace export unverified against the UI.
- No Sarvam pricing/usage API: prices live in our `price` table, costs are "computed".
- Sarvam introductory pricing for `sarvam-105b*` ends 2026-12-31 (dated price row).
- Open registration is on; decide whether to gate it. PII retention/deletion policy before go-live.

## Changelog

- 2026-12-06: Base app built (auth, SQLModel schemas, structlog, Langfuse request tracing, Alembic, tests). Agent-docs template and OKF `doc/` bundles added.
- 2026-12-06: Design spec and plan 1 (admin foundation) written; AGENTS.md rule 5 amended (admin sees all, user data by `user_id`).
- 2026-12-06: Plan 1 (admin foundation, tasks 1-14) built on `feat/admin-foundation`: admin models, API, prompt meter, price seed, CLI, latency probes, web admin UI, scripts. Plans 2-4 remain planned. Open Decisions: STT partial transcripts and usage-on-stream marked resolved (live-verified).
- 2026-12-06: Admin UI redesign built from `docs/design/ui-design-system.md` (tokens and theme, light/dark, app shell with sidebar, shared components, restyled pages, command palette). Voice console UI, `useToast` and Cmd+K create-from-palette extras remain for the voice plan. See [web_design_system](doc/feature/web_design_system.md).
- 2026-12-07: Voice runtime task 18: `tests/test_voice_e2e.py`, `scripts/live/{run_all,check_ws_call}.py`, `smoke.py --ws`, `make live`; open: no `eos` samples, `check_ws_call` not yet run live ([doc](doc/feature/infra_voice_checks.md)).
- 2026-12-07: Voice runtime task 11: `runtime/{events,pipeline,turn_store,tracing}.py` (turn generator, handoff with voice swap, ledger and latency rows, redacted Langfuse traces) ([doc](doc/feature/runtime_pipeline.md)).
- 2026-12-07: Voice runtime task 15: `web/src/features/talk` (AudioWorklet capture to 16 kHz PCM16, gapless PCM player, call WebSocket with first-message auth, call state machine, transcript reducer) and `refreshAccessToken` ([doc](doc/feature/web_call_client.md)).
- 2026-12-07: Voice runtime task 16: `/talk` "Talk to an agent" page (picker, plain status line, live transcript, handoff, latency chips) ([doc](doc/feature/web_talk_page.md)).
- 2026-12-07: Voice runtime task 13: `api/v1/ws_conversations.py` + `services/call_service.py` (first-message auth, close codes, concurrency and expiry limits), `authenticate_access_token` in deps ([doc](doc/feature/api_ws_conversations.md)).
- 2026-12-07: Voice runtime task 14: `api/v1/conversations.py` + `admin_conversations.py` + `services/conversation_service.py` (user-scoped and admin history with latency, usage, handoffs, cost) ([doc](doc/feature/api_conversations.md)).
- 2026-12-07: Voice runtime task 17b: `latency_sample.first_turn` (migration `e5f7a9b1c3d4`), first/later-turn response gap in admin latency stats, `interrupted_turns` on conversation summaries ([doc](doc/feature/service_latency.md)).
- 2026-12-07: Voice runtime task 12: `runtime/call_session.py` (greeting, audio to turns, barge-in, max-duration/idle watchdogs) and three voice settings ([doc](doc/feature/runtime_call_session.md)).
- 2026-12-06: Voice runtime task 8: `runtime/llm_turn.py` (streamed turn, reasoning split, usage, `transfer_to` detection; `ScriptedChat` test fake) ([doc](doc/feature/runtime_llm_turn.md)).
- 2026-12-06: Voice runtime task 7: `runtime/handoff.py` (`transfer_to`, targets from active agents) and `runtime/tools.py` (idempotent guarded tools, call-limit middleware) ([doc](doc/feature/runtime_handoff_tools.md)).
- 2026-12-06: Voice runtime task 6: `services/runtime_prompt.py` (layering platform/app/agent/tone/caller/briefing, orchestrator department roster from active agents, history window), digit read-back rule 5 ([doc](doc/feature/service_runtime_prompt.md)).
- 2026-12-06: Voice runtime task 5: conversation/turn/message reshaped, `handoff_event`, `usage_event`, `tool_call` added, ₹ ledger service (migration `9a2ee7347a0e`; `greet` latency stage).
