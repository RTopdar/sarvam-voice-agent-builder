# Implementation Plan — Voice Agent Platform

Narrative architecture and open decisions. Kept in sync with the codebase by the doc-sync flow (AGENTS.md rule #4). Drift between this file and the code is a bug.

Records what is built, plus the planned work condensed below.

## Status

Active dev, **base app only** (scaffold + auth). Auth, schemas, logging and tracing work end to end against Postgres. No agent, connector, citation or voice code yet. Speech/LLM provider (Sarvam, OpenAI-compatible) is deferred and must stay behind interfaces.

## Components

- **core/** — [config](doc/feature/core_config.md), [logging](doc/feature/core_logging.md), [security](doc/feature/core_security.md), [tracing](doc/feature/core_tracing.md)
- **db/** — async engine + session factory ([db_engine](doc/feature/db_engine.md))
- **models/** — all 11 SQLModel tables from the original plan; only `User`/`RefreshToken` are used by routes ([overview](doc/feature/architecture_overview.md))
- **schemas/** — strict pydantic API payloads ([schemas_user](doc/feature/schemas_user.md))
- **repositories/** — pure DB access ([repo_users](doc/feature/repo_users.md))
- **services/** — business rules ([service_auth](doc/feature/service_auth.md), [service_user](doc/feature/service_user.md))
- **api/** — deps, middleware, `/api/v1/auth`, `/api/v1/users`, `/health` ([app_main](doc/feature/app_main.md))
- **migrations/** — Alembic, one initial revision ([migrations_alembic](doc/feature/migrations_alembic.md))
- **tests/** — auth flow on in-memory SQLite ([tests_suite](doc/feature/tests_suite.md))

Not built yet: everything listed under Planned (admin foundation is plan 1).

## Architecture

- Layering `api → services → repositories → models`; API never touches the DB directly.
- App factory `create_app()`; settings, engine, session factory and Langfuse client live on `app.state` (tests swap them).
- Auth: HS256 JWT access (15 min) + refresh (7 d). Refresh stored as SHA-256 hash, rotated on use; replay of a rotated token revokes all of the user's refresh tokens. Login timing equalised with a dummy hash.
- Strictness: every API payload derives `StrictModel` (extra=forbid, strict, trimmed); settings validated at boot (`JWT_SECRET` ≥ 32 chars).
- Observability: structlog (JSON in prod, console in dev, secret-key redaction, per-request contextvars). Langfuse span per request with `langfuse_trace_id` in logs; tracing disabled when keys are empty.
- Infra: Postgres via docker-compose on host port **5436** (5432–5435 taken locally). Langfuse is the pre-existing local instance on :3000, not bundled.
- Schema changes only via Alembic; SQLite is for tests only.
- uuid7 ids (`uuid_utils`), tz-aware timestamps.
- `Citation.metadata` renamed `source_metadata` (reserved attribute in SQLAlchemy).

## Planned (not built)

Source of truth for the design: `docs/superpowers/specs/2026-12-06-voice-agent-builder-design.md`. Plans: `docs/superpowers/plans/`.

Product: a BPO-facing platform. **App** → one **orchestrator** agent → **department** agents (owned by one app, no sharing). Admin (`is_superuser`) builds apps/agents/templates and sees prices and costs; end users talk to an app by voice. Cost/token/latency observability is the priority.

Framework rules: LangChain only (`create_agent` + middleware via `langchain-sarvam`), no custom LangGraph graphs. Voice transport is WebSocket only. Handoff (not agent-as-tool): orchestrator calls platform tool `transfer_to(target, issue_summary, announcement)` (`return_direct`), hub-and-spoke, incoming agent must open with a confirmation of the received summary (code-owned platform rule). `AgentLink` and the cycle check are removed.

1. **Admin foundation** (plan 1, in progress) — `User.preferred_language`, App/Agent/PromptTemplate/Price models, admin API (apps, agents, templates, prices, prompt preview, model catalog), prompt composition + tiktoken meter, price seed, admin web UI in `web/`.
2. **Conversation runtime** — platform rule to read back digit sequences and confirm them before acting, per-turn `create_agent` from the active agent, handoff + `HandoffEvent`, `UsageEvent` ledger, reasoning stripped (only `content` reaches TTS), tool-call limits and idempotent tool wrapper, Langfuse session/turn spans.
3. **Voice** — telephony-grade STT evaluation harness (8 kHz μ-law degradation, noise, code-mixed speech, WER + digit accuracy; spec §8c), response-gap (`e2e`, p90, 1 s budget) and end-of-speech (`eos`) latency recording, WebSocket endpoint, server-side Silero VAD (`pysilero-vad`) gating audio to Sarvam realtime STT, TTS streaming (`bulbul:v4-flash`), barge-in, end-user browser page.
4. **Dashboards + estimator** — cost/token/latency per conversation/agent/app, prompt-layer split, estimator calibrated from the ledger.
5. **Later** — tools/connectors, telephony/IVR + phone-number→app mapping, citations, hardening (rate limits, retention/deletion).

## Open Decisions

- Real Langfuse keys not yet configured; trace export unverified against the UI.
- Unverified Sarvam facts: raw `usage` cached/reasoning token fields via `langchain-sarvam`; realtime STT billing basis (audio sent vs speech only); realtime STT connect latency vs keep-alive.
- No Sarvam pricing/usage API: prices live in our `price` table, costs are "computed".
- Sarvam introductory pricing for `sarvam-105b*` ends 2026-12-31.
- Open registration is on; decide whether to gate it. PII retention/deletion policy before go-live.

## Changelog

- 2026-12-06: Base app built (auth, SQLModel schemas, structlog, Langfuse request tracing, Alembic, tests). Agent-docs template and OKF `doc/` bundles added.
- 2026-12-06: Design spec and plan 1 (admin foundation) written; AGENTS.md rule 5 amended (admin sees all, user data by `user_id`).
