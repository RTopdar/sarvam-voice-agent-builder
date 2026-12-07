# Voice Agent Builder

A voice agent builder for Indian call centres and BPO teams, built on [Sarvam AI](https://www.sarvam.ai/). Admins design multi-agent voice apps: each app has one orchestrator agent that greets the caller, listens, and hands off to department agents such as billing or support, carrying the issue with it. Each agent runs a speech-to-text, LLM, text-to-speech (STT → LLM → TTS) pipeline with its own prompt, tone, language, voice and model. The backend is FastAPI with LangChain for agent execution and Postgres for state; the admin UI is React with MUI. Every model call is meant to be traced in Langfuse, and cost and latency are first-class: tokens, rupee cost and measured response gaps per stage, turn, agent and app. Target languages include Hinglish, Tamil-English and other Indian languages.

> **Status: early.** The admin foundation is built: apps, agents, prompt templates, prices, the model catalog, a token meter and latency probes, with an admin UI. The conversation runtime, handoff, voice and cost dashboards are planned, not built. See [Status](#status).

## Contents

- [Status](#status)
- [Design highlights](#design-highlights)
- [Architecture](#architecture)
- [Quickstart](#quickstart)
- [Measured, not advertised](#measured-not-advertised)
- [Configuration](#configuration)
- [API overview](#api-overview)
- [Project layout](#project-layout)
- [Testing](#testing)
- [Security notes](#security-notes)
- [Known limits](#known-limits)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## Status

| Area | Status | Notes |
|---|---|---|
| Auth and users | Built | Register, login, refresh (rotating) and logout. Access token 15 min, refresh token 7 days |
| Apps, agents, prompt templates | Built | CRUD behind admin auth. Agents belong to one app. One orchestrator per app. Templates are copied into agents. An agent's `version` increments only when instructions, tone, model, model parameters, languages or voice change |
| Agent config validated against the documented Sarvam schema (offline) | Built | `model_params` (temperature, top_p, max_tokens, reasoning_effort) and voice (`bulbul:v4-flash` or `bulbul:v3`, speaker per model) are checked at the API. Nothing is sent to Sarvam to check them; `scripts/live_check_sarvam.py` is an opt-in live check |
| Prompt composition and token meter | Built | Layers are counted with tiktoken `o200k_base`. Shown as an estimate, not a bill |
| Voice picker | Built | The agent editor lists only the Sarvam speakers that fit the chosen languages, from the installed SDK catalog |
| Rupee price table | Built | Seeded from the Sarvam pricing page (ex-GST), admin-editable, with dated price windows |
| Live Sarvam model catalog | Built | Fetched from Sarvam `/v2/models` with a TTL cache. Chat models that support tools, joined with prices. Models without a price show "price unknown" |
| Latency probes | Built | Streamed probes per model, with p50, p90 and p95 and a 1 s response-gap budget flag |
| Admin web UI | Built | Login, apps and agent editor, model picker with prices and measured TTFT, templates, prices, latency dashboard |
| Scripts | Built | `scripts/dev.sh`, `scripts/test.sh`, `scripts/smoke.py` |
| Conversation runtime and agent handoff | Planned | Plan 2. Per-turn `create_agent`, hub-and-spoke handoff, usage ledger |
| WebSocket voice, server-side VAD, live partial transcripts, barge-in | Planned | Plan 3 |
| Telephony-grade STT evaluation (8 kHz, noise, code-mixed speech, digit accuracy) | Planned | Plan 3 |
| Cost dashboards and cost estimator | Planned | Plan 4 |
| Tools and connectors, telephony/IVR, citations, retention and deletion | Later | Not scheduled |

Plan 1 (admin foundation) is built. Plans 2 to 4 are planned. Details are in [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

## Design highlights

- **Hub-and-spoke handoff (planned).** The orchestrator transfers to a department agent through a platform tool. The incoming agent opens by confirming what it received ("As per the info I received… am I correct?"). This is a platform rule that admins cannot edit out.
- **Measured latency, not advertised latency.** The headline metric is the response gap: the time from the caller stopping speaking to the first audio byte. It is reported as p90 against a 1 s budget, because a longer pause on a phone line reads as a dropped call.
- **Reasoning is never spoken (planned).** Reasoning text will feed neither TTS nor stored history. Reasoning tokens are still counted and billed at the output rate.
- **Computed costs.** Sarvam has no usage or pricing API. Costs are rupee amounts computed from measured units and a pinned price row, and the UI labels them as computed.
- **One deployment per client.** Admins see all apps and agents. End-user data is filtered by user.
- **Digit safety for voice (planned).** Agents will read back digit sequences such as account numbers and confirm them before acting.

## Architecture

Solid lines are built. Dashed lines and grey nodes are planned.

```mermaid
flowchart LR
    Admin["Admin web UI<br/>React, MUI, Redux Toolkit"]
    Caller["End-user voice page"]:::planned

    subgraph Backend["FastAPI backend"]
        API["REST /api/v1<br/>auth, users, admin"]
        Services["Services<br/>prompt, prices, latency, model catalog"]
        Probe["Latency probe<br/>streamed ChatSarvam"]
        WS["WebSocket voice endpoint"]:::planned
        VAD["Server-side VAD"]:::planned
        Runtime["Conversation runtime<br/>orchestrator, handoff"]:::planned
    end

    PG[("Postgres 17")]
    LF["Langfuse<br/>local, :3000"]

    subgraph Sarvam["Sarvam AI"]
        Catalog["Model catalog<br/>/v2/models"]
        Chat["Chat LLM<br/>sarvam-105b and others"]
        STT["Realtime STT<br/>saaras"]:::planned
        TTS["TTS<br/>bulbul:v4-flash"]:::planned
    end

    Admin -->|JSON| API
    API --> Services --> PG
    API --> PG
    Services --> Catalog
    Services --> Probe --> Chat
    API -->|request traces| LF

    Caller -.->|mic audio frames| WS
    WS -.-> VAD -.->|speech only| STT
    WS -.-> Runtime -.-> Chat
    Runtime -.-> TTS -.->|audio| WS
    Runtime -.->|turn traces| LF

    classDef planned fill:#f4f4f4,stroke:#999,stroke-dasharray:5 5,color:#666
```

Layering is `api → services → repositories → models`. The API never touches the database directly. The app is built by a `create_app()` factory.

## Quickstart

### Prerequisites

- Python 3.12 or newer, with [uv](https://docs.astral.sh/uv/)
- Node.js 22 or newer, with npm
- Docker with the compose plugin, for Postgres
- `curl` and `openssl` (optional; the dev script falls back to Python for the secret)
- A Sarvam API key, only for the live model catalog and latency probes. The app starts without one
- Optional: a local Langfuse instance on `http://localhost:3000`. With empty keys, tracing is disabled

### One command

```bash
make dev                                  # same as: bash scripts/dev.sh
```

`scripts/dev.sh` does the following, in order:

1. Creates `.env` from `.env.example` if it is missing, with a generated 64-character hex `JWT_SECRET`.
2. Starts Postgres 17 with `docker compose` on `127.0.0.1:5436` and waits for it to be healthy.
3. Installs Python dependencies if `.venv` is missing, then runs `alembic upgrade head`.
4. Seeds the default rupee price table. This is safe to re-run.
5. Creates the bootstrap admin (default `admin@example.com`). If it is new, the script prints a random password once. Set `ADMIN_EMAIL` and `ADMIN_PASSWORD` to choose your own. An existing admin is left untouched.
6. Installs web dependencies with `npm ci` if needed.
7. Starts the API on `http://localhost:8000` and the admin UI on `http://localhost:5173`. Logs go to `.run/api.log` and `.run/web.log`.

Ctrl-C stops both servers. Use `bash scripts/dev.sh --no-web` to start only Postgres and the API. Run `bash scripts/dev.sh --help` for the options.

Open http://localhost:5173 and sign in with the admin account. API docs are at http://localhost:8000/docs.

### Manual steps

These are the same steps the script runs, if you prefer to run them yourself.

```bash
uv sync
docker compose up -d postgres             # Postgres 17 on 127.0.0.1:5436
cp .env.example .env                      # then set JWT_SECRET (openssl rand -hex 32)
uv run alembic upgrade head
uv run python -m vap.cli seed-prices
uv run python -m vap.cli seed-demo         # optional: demo app + 5 agents (incl. Bengali), seeded once (skipped if demo-bank ever existed)
uv run python -m vap.cli create-admin --email you@example.com --password 'choose-a-strong-password'
uv run uvicorn vap.main:create_app --factory --reload --ws-max-size 16000

# second terminal
cd web
npm install
npm run dev                               # http://localhost:5173, proxies /api to localhost:8000
```

`create-admin` accepts `--reset-password` to change the password of an existing user. Passing `--password` on the command line stores it in your shell history, so clear it afterwards.

## Measured, not advertised

The latency probe (`POST /api/v1/admin/latency/probe`) sends streamed requests to a chosen model, sequentially, one probe at a time per process. It records time to first token (TTFT), total time and whether the run produced content. Results are stored as samples and summarised as p50, p90 and p95. The dashboard flags only the end-to-end (`e2e`) stage when its p90 is over `RESPONSE_GAP_BUDGET_MS` (default 1000 ms). The end-to-end response gap is the number the product is judged on, and it is still to be measured once voice exists.

One live probe run has been verified on a development machine. Streamed usage arrives on a trailing empty-content chunk, so tokens per second are reported:

| Model | Tokens per second | TTFT p50 |
|---|---|---|
| `sarvam-105b-conversations` | about 418 | 289 ms |
| `sarvam-105b` (reasoning model) | about 254 | 1165 ms |

The reasoning model took about four times longer to reach the first spoken word. These figures come from one small run and will change with load, network and time of day. Treat them as a starting point, not a benchmark.

## Configuration

Settings are read from `.env`, which is copied from `.env.example`. Never commit `.env`.

| Variable | Default in `.env.example` | Purpose |
|---|---|---|
| `ENV` | `dev` | `dev` or `prod`. Prod logs JSON; dev logs to the console |
| `LOG_LEVEL` | `INFO` | structlog level |
| `DATABASE_URL` | `postgresql+asyncpg://vap:vap@localhost:5436/vap` | Postgres connection (matches `docker-compose.yml`) |
| `JWT_SECRET` | empty | Required. At least 32 characters; values containing `change-me` are rejected. `scripts/dev.sh` generates one, or use `openssl rand -hex 32` |
| `ALLOW_REGISTRATION` | on in `dev`, off in `prod` | Set to `true` or `false` to override. When off, `POST /auth/register` returns 403 |
| `RATE_LIMIT_ENABLED` | `true` | Per-IP limit of 10 requests a minute on `/auth/login` and `/auth/register` (429 beyond it). In memory, single process |
| `ACCESS_TOKEN_TTL_MIN` | `15` | Access token lifetime, minutes |
| `REFRESH_TOKEN_TTL_DAYS` | `7` | Refresh token lifetime, days |
| `SARVAM_API_KEY` | empty | Sarvam subscription key. Secret, never logged. Needed for latency probes (503 without it). The model list is public |
| `SARVAM_PLAN_TIER` | `pay_as_you_go` | `pay_as_you_go`, `pro`, `growth` or `business`. Selects the price column |
| `LANGFUSE_HOST` | `http://localhost:3000` | Local Langfuse URL |
| `LANGFUSE_PUBLIC_KEY` | empty | Empty disables tracing |
| `LANGFUSE_SECRET_KEY` | empty | Empty disables tracing. Secret |
| `RESPONSE_GAP_BUDGET_MS` | `1000` | p90 response gap above this is flagged over budget |

## API overview

Routes are under `/api/v1`, except `/health` at the root. Admin routes require a superuser account (`User.is_superuser`).

| Method | Path | Purpose | Access |
|---|---|---|---|
| POST | `/auth/register` | Create an account (non-admin) | Public |
| POST | `/auth/login` | Issue access and refresh tokens | Public |
| POST | `/auth/refresh` | Rotate the refresh token | Public |
| POST | `/auth/logout` | Revoke the refresh token | Public |
| GET, PATCH | `/users/me` | Read or update your profile | Signed in |
| GET, PATCH, DELETE | `/users/{user_id}` | Manage another user | Admin |
| GET, POST | `/admin/templates` | List or create prompt templates | Admin |
| GET, PATCH, DELETE | `/admin/templates/{template_id}` | Read, update or delete a template | Admin |
| GET, POST | `/admin/apps` | List or create apps | Admin |
| GET, PATCH, DELETE | `/admin/apps/{app_id}` | Read, update or deactivate an app (soft delete, no reactivate) | Admin |
| GET, POST | `/admin/apps/{app_id}/agents` | List or create agents in an app | Admin |
| POST | `/admin/apps/{app_id}/orchestrator` | Set the app's orchestrator agent | Admin |
| GET, PATCH, DELETE | `/admin/agents/{agent_id}` | Read, update or deactivate an agent (soft delete, no reactivate) | Admin |
| POST | `/admin/prompt-preview` | Compose the prompt and return the token estimate | Admin |
| GET, POST | `/admin/prices` | List or add price rows | Admin |
| PATCH | `/admin/prices/{price_id}` | Edit a price row | Admin |
| GET | `/admin/models` | Live Sarvam chat model catalog, joined with prices | Admin |
| POST | `/admin/latency/probe` | Run a latency probe against one or more models | Admin |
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
  models/        SQLModel tables (user, app, agent, price, latency_sample, ...)
  schemas/       strict pydantic payloads (StrictModel base)
  repositories/  database access only
  services/      business rules: agents, apps, prompt, prices, latency, model catalog
  seed/          default price table
  prompts/       platform prompt rules
  cli.py         create-admin, seed-prices, seed-demo
  main.py        create_app() factory
migrations/      Alembic revisions
tests/           pytest suite (in-memory SQLite)
web/src/
  app/           router, store, theme, layout
  features/      one folder per area: apps, agents, auth, latency, models, prices, prompt, templates
  hooks/, lib/, types/, test/
docs/superpowers/
  specs/         design spec
  plans/         implementation plans (plan 1 of 4)
doc/feature/     OKF concept bundle describing each module
scripts/         dev.sh, test.sh, smoke.py, check_line_cap.sh (see scripts/README.md)
```

## UI

The admin UI follows a calm, Notion/Linear-style design system ([`docs/design/ui-design-system.md`](docs/design/ui-design-system.md)): one teal accent, Inter, bordered surfaces, light and dark themes (system by default, toggle in the sidebar), a collapsible sidebar, tabular numbers, and a Ctrl/Cmd+K command palette to jump between pages, apps and agents. Status is always text plus a dot or icon, and the latency charts have a "Show as table" alternative.

## Testing

Every check in one command:

```bash
make test                                 # same as: bash scripts/test.sh
```

`scripts/test.sh` runs ruff, pyright, pytest, the 500-line source cap, then the web lint, typecheck, vitest and build. It stops at the first failure.

```bash
bash scripts/test.sh --py                 # backend only (make test-py)
bash scripts/test.sh --web                # frontend only (make test-web)
```

To smoke-test the admin flow against a running API (`make dev` in another terminal):

```bash
ADMIN_EMAIL=admin@example.com ADMIN_PASSWORD='<printed by dev.sh>' uv run python scripts/smoke.py
```

`smoke.py` also reads `BASE_URL` (default `http://localhost:8000`). It creates a temporary app, agents and template, checks the orchestrator switch, prompt preview, model list and prices, and checks that a non-admin user gets 403 on admin routes. It then deactivates what it created. Set `SMOKE_LIVE_PROBE=1` to add a live latency probe, which needs `SARVAM_API_KEY` on the server. `make smoke` runs the same script.

The web suite has 88 tests at the time of writing (vitest, all passing). The backend suite runs on in-memory SQLite, so Postgres is needed only to run the app itself.

## Security notes

- **Admin is a superuser.** `is_superuser` grants full access to every app, agent, price and latency record. Give it only to people who should have that.
- **Registration is gated by `ALLOW_REGISTRATION`.** It defaults to on in `dev` and off in `prod`. When on, `POST /auth/register` creates non-admin users without review.
- **Set a real `JWT_SECRET`.** The app refuses secrets shorter than 32 characters and any containing `change-me`. `.env.example` leaves it blank; `scripts/dev.sh` generates one and sets `.env` to mode 600.
- **Tokens live in browser localStorage.** This is a deliberate trade-off for an internal admin tool. It means any script running in the admin page could read them, so do not serve the UI on untrusted origins.
- **Rate limiting is minimal.** `/auth/login` and `/auth/register` allow 10 requests a minute per IP, kept in process memory. It does not cover the probe endpoint, resets on restart, and sees only the proxy's IP behind a reverse proxy.
- **Prod serves no `/docs`, `/redoc` or `/openapi.json`.**
- Secrets are not written to config JSON, logs or API responses. Probe errors are logged by exception class only.

## Known limits

- The `sarvam-105b` and `sarvam-105b-conversations` introductory price ends on 2026-12-31. After that the model picker shows "price unknown" until you add the new price on the Prices page. No successor price is seeded.
- Rate limiting is per process and in memory (see Security notes).
- Deploy behind a reverse proxy with `uvicorn vap.main:create_app --factory --ws-max-size 16000 --proxy-headers --forwarded-allow-ips=<proxy ip>`. Without it every request appears to come from the proxy's IP and shares one rate-limit bucket. List only your proxy's IP, never `*`, or clients can spoof their address.

## Roadmap

1. **Admin foundation** (built). Apps, agents, templates, prices, model catalog, prompt token meter, latency probes and the admin UI. Plan: [`docs/superpowers/plans/2026-12-06-admin-foundation.md`](docs/superpowers/plans/2026-12-06-admin-foundation.md)
2. **Conversation runtime** (planned). Per-turn agent execution with LangChain `create_agent`, hub-and-spoke handoff to department agents, usage ledger, text streaming, tool-call limits.
3. **Voice** (planned). WebSocket audio, server-side VAD, realtime STT with live partial transcripts, streamed TTS, barge-in, and telephony-grade STT evaluation.
4. **Dashboards and estimator** (planned). Cost, token and latency views per conversation, agent, app and day. A cost estimator calibrated from real usage.
5. **Later.** Tools and connectors, telephony and IVR, citations, rate limits, retention and deletion.

Design spec: [`docs/superpowers/specs/2026-12-06-voice-agent-builder-design.md`](docs/superpowers/specs/2026-12-06-voice-agent-builder-design.md)
Architecture notes and open decisions: [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md)
Architecture bundle, one concept file per module: [`doc/feature/index.md`](doc/feature/index.md)

## Contributing

Read [`AGENTS.md`](AGENTS.md) first. It holds the project conventions. The main ones:

- Async everywhere. No synchronous I/O in request paths.
- Use `structlog.get_logger()`. No `print` and no bare `logging`. Never log secrets, tokens or raw audio.
- Schema changes go through Alembic only: `uv run alembic revision --autogenerate -m "message"`.
- Every API payload derives `StrictModel`. Layering is `api → services → repositories → models`.
- Source files stay under 500 lines.
- Type hints everywhere. Use `uv` for all dependency and run commands.

Before you claim a change is done, run `uv run ruff check . && uv run pyright && uv run pytest` and the web checks in [Testing](#testing).

## License

MIT. See [`LICENSE`](LICENSE).
