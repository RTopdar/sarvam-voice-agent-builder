# Voice Agent Builder

A voice agent builder for call centres: admins design multi-agent voice apps on Sarvam AI, and callers talk to them in Indian languages, including Hinglish and Tamil-English.

This repo is a FastAPI backend and a React admin UI. Each app has one orchestrator agent that greets the caller and hands off to department agents, such as billing or support, with the issue carried over. The product priority is cost and latency visibility: tokens, rupee cost and measured response gaps per stage, turn, agent and app.

> **Status: early.** The admin backend and UI foundation work. The conversation runtime, voice, and cost dashboards are planned, not built. See [Status](#status).

## Status

| Area | Status | Notes |
|---|---|---|
| Auth (register, login, refresh, logout), users | Working | JWT access (15 min) and rotating refresh tokens (7 d) |
| Admin apps, agents, prompt templates | Working | Plan 1, still in progress. Orchestrator rule, template copy, agent versioning |
| Agent config validated against Sarvam parameters | Working | Plan 1, Task 8b |
| Prompt composition and token meter | Working | tiktoken `o200k_base`, labelled as an estimate |
| Rupee price table | Working | Seeded from the Sarvam pricing page, admin-editable, ex-GST |
| Live Sarvam model catalog | Working | Fetched from Sarvam `/v2/models` with a TTL cache |
| Measured latency probes | Working | Records p50, p90 and p95 per model and stage |
| Admin web UI | Scaffold in progress | Login, apps, agent editor, templates, prices, latency pages |
| Conversation runtime and agent handoff | Planned | Plan 2 |
| WebSocket voice, server-side VAD, live partial transcripts, barge-in | Planned | Plan 3 |
| Telephony-grade STT evaluation (8 kHz, noise, code-mixed speech) | Planned | Plan 3 |
| Cost dashboards and cost estimator | Planned | Plan 4 |
| Tools and connectors, telephony/IVR, citations, retention and deletion | Later | Not scheduled |

## Design highlights

- **Hub-and-spoke handoff.** The orchestrator transfers to a department agent through a platform tool. The incoming agent must open by confirming what it received: "As per the info I received… am I correct?" This rule is enforced by the platform and cannot be edited out by an admin.
- **Measured latency, not advertised latency.** The headline metric is the response gap (caller stops speaking to first audio byte), reported as p90. The budget is 1 s, because a longer pause on a phone line reads as a dropped call.
- **Reasoning is never spoken.** Reasoning text feeds neither TTS nor stored history. Reasoning tokens are still counted and billed at the output rate.
- **Cost computed per stage.** Costs are rupee amounts computed from measured units and a pinned price row. Sarvam has no usage or pricing API, so the UI labels these figures as computed.
- **One deployment per client.** Admins see all apps and agents. End-user data is filtered by user.
- **Digit safety for voice.** Planned: agents read back digit sequences such as account numbers and confirm them before acting.

## Architecture

Solid lines are built. Dashed lines and grey nodes are planned.

```mermaid
flowchart LR
    Admin["Admin web UI<br/>React, MUI, RTK Query"]
    Caller["End-user voice page<br/>(planned)"]:::planned

    subgraph Backend["FastAPI backend"]
        API["REST /api/v1<br/>auth, users, admin"]
        Services["Services<br/>prompt, prices, latency, model catalog"]
        WS["WebSocket voice endpoint"]:::planned
        VAD["Server-side VAD"]:::planned
        Runtime["Conversation runtime<br/>orchestrator, handoff"]:::planned
    end

    PG[("Postgres 17")]
    LF["Langfuse<br/>local, :3000"]

    subgraph Sarvam["Sarvam AI"]
        Catalog["Model catalog<br/>/v2/models"]
        STT["Realtime STT<br/>saaras"]:::planned
        LLM["Chat LLM<br/>via ChatSarvam"]:::planned
        TTS["TTS<br/>bulbul:v4-flash"]:::planned
    end

    Admin -->|JSON| API
    API --> Services --> PG
    API --> PG
    Services --> Catalog
    API -.->|request traces| LF

    Caller -.->|mic audio frames| WS
    WS -.-> VAD -.->|speech only| STT
    WS -.-> Runtime -.-> LLM
    Runtime -.-> TTS -.->|audio| WS
    Runtime -.->|turn traces| LF

    classDef planned fill:#f4f4f4,stroke:#999,stroke-dasharray:5 5,color:#666
```

## Quickstart

### Prerequisites

- Python 3.12 or newer, with [uv](https://docs.astral.sh/uv/)
- Node.js 22 or newer
- Docker, for Postgres
- A Sarvam API key, for the live model catalog and latency probes
- Optional: a local Langfuse instance on `http://localhost:3000`. Leave the keys empty to disable tracing.

### Backend

```bash
uv sync
docker compose up -d postgres            # Postgres 17 on 127.0.0.1:5436
cp .env.example .env                     # then set JWT_SECRET (openssl rand -hex 32) and SARVAM_API_KEY
uv run alembic upgrade head
uv run python -m vap.cli seed-prices     # default rupee price table (safe to re-run)
uv run python -m vap.cli create-admin --email you@example.com --password 'choose-a-strong-password'
uv run uvicorn vap.main:create_app --factory --reload
```

The API runs on `http://127.0.0.1:8000`. Interactive docs are at `/docs`, and the health check is at `/health`.

`create-admin` accepts `--reset-password` to change the password of an existing user. Passing `--password` on the command line stores it in your shell history, so clear it afterwards.

### Admin web UI

```bash
cd web
npm install
npm run dev                              # http://localhost:5173, proxies /api to localhost:8000
```

Sign in with the admin account you created. A helper script, `scripts/dev.sh`, that starts both servers is planned (Plan 1, Task 14). It does not exist yet.

## Configuration

Settings are read from `.env` (copied from `.env.example`). Never commit `.env`.

| Variable | Default in `.env.example` | Purpose |
|---|---|---|
| `ENV` | `dev` | `dev` or `prod`. Prod logs JSON; dev logs to the console |
| `LOG_LEVEL` | `INFO` | structlog level |
| `DATABASE_URL` | `postgresql+asyncpg://vap:vap@localhost:5436/vap` | Postgres connection (matches `docker-compose.yml`) |
| `JWT_SECRET` | placeholder | Required. At least 32 characters. Replace it |
| `ACCESS_TOKEN_TTL_MIN` | `15` | Access token lifetime, minutes |
| `REFRESH_TOKEN_TTL_DAYS` | `7` | Refresh token lifetime, days |
| `SARVAM_API_KEY` | empty | Sarvam subscription key. Secret, never logged. Needed for latency probes (503 without it); the model list endpoint is public |
| `SARVAM_PLAN_TIER` | `pay_as_you_go` | `pay_as_you_go`, `pro`, `growth` or `business`. Selects the price column |
| `LANGFUSE_HOST` | `http://localhost:3000` | Local Langfuse URL |
| `LANGFUSE_PUBLIC_KEY` | empty | Empty disables tracing |
| `LANGFUSE_SECRET_KEY` | empty | Empty disables tracing. Secret |
| `RESPONSE_GAP_BUDGET_MS` | `1000` | p90 response gap above this is flagged over budget |

## API overview

Routes are under `/api/v1`, except `/health` at the root. Admin routes require a superuser account (`User.is_superuser`).

| Method | Path | Purpose | Access |
|---|---|---|---|
| POST | `/auth/register` | Create an account | Public |
| POST | `/auth/login` | Issue access and refresh tokens | Public |
| POST | `/auth/refresh` | Rotate the refresh token | Public |
| POST | `/auth/logout` | Revoke the refresh token | Public |
| GET, PATCH | `/users/me` | Read or update your profile | Signed in |
| GET, PATCH, DELETE | `/users/{user_id}` | Manage another user | Admin |
| GET, POST | `/admin/templates` | List or create prompt templates | Admin |
| GET, PATCH, DELETE | `/admin/templates/{template_id}` | Read, update or delete a template | Admin |
| GET, POST | `/admin/apps` | List or create apps | Admin |
| GET, PATCH, DELETE | `/admin/apps/{app_id}` | Read, update or delete an app | Admin |
| GET, POST | `/admin/apps/{app_id}/agents` | List or create agents in an app | Admin |
| POST | `/admin/apps/{app_id}/orchestrator` | Set the app's orchestrator agent | Admin |
| GET, PATCH, DELETE | `/admin/agents/{agent_id}` | Read, update or delete an agent | Admin |
| POST | `/admin/prompt-preview` | Compose the prompt and return the token estimate | Admin |
| GET, POST | `/admin/prices` | List or add price rows | Admin |
| PATCH | `/admin/prices/{price_id}` | Edit a price row | Admin |
| GET | `/admin/models` | Live Sarvam chat model catalog, joined with prices | Admin |
| POST | `/admin/latency/probe` | Run a latency probe against a model | Admin |
| GET | `/admin/latency` | p50, p90 and p95 statistics | Admin |
| GET | `/admin/latency/series` | Latency samples over time | Admin |
| GET | `/health` | Liveness and database check | Public |

## Project layout

```
src/vap/
  api/           FastAPI app wiring, deps, middleware
    v1/          routers: auth, users, admin_* (one module per resource)
  core/          settings, logging, security, tracing, Sarvam language table
  db/            async engine and session factory
  models/        SQLModel tables (agent, app, conversation, price, latency, user, ...)
  schemas/       strict pydantic payloads (StrictModel base)
  repositories/  database access only
  services/      business rules: agents, apps, prompt, prices, latency, model catalog
  seed/          default price table
  prompts/       platform prompt rules
  cli.py         create-admin, seed-prices
  main.py        create_app() factory
migrations/      Alembic revisions
tests/           pytest suite (SQLite for tests, Postgres for the app)
web/src/
  app/           router, store, theme, layout
  features/      one folder per area: apps, agents, templates, prices, latency, models, prompt, auth
  hooks/, lib/, types/, test/
docs/superpowers/
  specs/         design spec
  plans/         implementation plans (plan 1 of 4)
scripts/         check_line_cap.sh
```

## Testing

```bash
uv run ruff check . && uv run pyright && uv run pytest
cd web && npm test -- --run              # vitest, single run
cd web && npm run lint && npm run typecheck && npm run build
bash scripts/check_line_cap.sh           # fails on any source file over 500 lines
```

The backend tests use an in-memory SQLite database. Postgres is only needed to run the app itself.

## Roadmap

1. **Admin foundation** (in progress). Apps, agents, templates, prices, model catalog, prompt token meter, latency probes, admin UI. Plan: [`docs/superpowers/plans/2026-12-06-admin-foundation.md`](docs/superpowers/plans/2026-12-06-admin-foundation.md)
2. **Conversation runtime.** Per-turn agent execution with LangChain, handoff to department agents, usage ledger, text streaming, tool-call limits.
3. **Voice.** WebSocket audio, server-side VAD, realtime STT with live partial transcripts, streamed TTS, barge-in, telephony-grade STT evaluation.
4. **Dashboards and estimator.** Cost, token and latency views per conversation, agent, app and day. A cost estimator calibrated from real usage.
5. **Later.** Tools and connectors, telephony and IVR, citations, rate limits, retention and deletion.

Design spec: [`docs/superpowers/specs/2026-12-06-voice-agent-builder-design.md`](docs/superpowers/specs/2026-12-06-voice-agent-builder-design.md)
Architecture notes and open decisions: [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md)

## Contributing

Read [`AGENTS.md`](AGENTS.md) first. The main conventions:

- Async everywhere. No synchronous I/O in request paths.
- Use `structlog.get_logger()`. No `print` and no bare `logging`. Never log secrets, tokens or raw audio.
- Schema changes go through Alembic only: `uv run alembic revision --autogenerate -m "message"`.
- Every API payload derives `StrictModel`. Layering is `api → services → repositories → models`.
- Source files stay under 500 lines.
- Type hints everywhere. Use `uv` for all dependency and run commands.

## License

License: not yet chosen.
