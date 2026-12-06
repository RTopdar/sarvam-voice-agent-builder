# Admin Foundation (Plan 1 of 4) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An admin can log in to a web UI, create apps and agents (orchestrator + departments), reuse prompt templates, pick a Sarvam model with live prices and **measured latency**, see a live token estimate of the system instructions, and view a latency dashboard.

**Architecture:** Extend the existing FastAPI app (`api → services → repositories → models`) with admin-only routes under `/api/v1/admin`; "admin" = existing `User.is_superuser`. A Vite + React 19 + TypeScript SPA in `web/` (Redux Toolkit + RTK Query, React Hook Form + zod, MUI) talks to it through a dev proxy. Measured latency (not advertised) is recorded in a `latency_sample` table, written by admin probes now and by live conversations later. Prompt composition and token counting live in backend services so Plan 2's runtime reuses them.

**Tech Stack:** FastAPI, SQLModel, Alembic, httpx, tiktoken 0.14 (`o200k_base`), pytest (SQLite in-memory); Vite, React 19, TypeScript (strict), `@reduxjs/toolkit` (RTK Query), `react-redux`, `react-hook-form` + `zod` + `@hookform/resolvers`, `@mui/material` + `@mui/x-charts`, `react-router`, vitest + `@testing-library/react`, ESLint (typescript-eslint).

**Spec:** `docs/superpowers/specs/2026-12-06-voice-agent-builder-design.md` (read §5, §6, §10, §14, Appendix A first).

**Plan sequence:** 1 Admin foundation (this) → 2 Conversation runtime (text turn, handoff, ledger, Langfuse) → 3 Voice (WebSocket, VAD, STT/TTS, end-user page) → 4 Dashboards + cost estimator.

## Global Constraints

- Frontend: server state only via RTK Query (no hand-rolled fetch in components); forms only via React Hook Form + zod schemas; MUI components and one theme; route-level code splitting with `React.lazy`; no `any`; no file over 500 lines (backend and `web/src`), enforced by `scripts/check_line_cap.sh`; small focused components, one per file.
- Latency: record *measured* values only (first token, first content token, total, tokens/s); never display vendor-advertised numbers as if measured. Percentiles p50/p95 computed in Python over a capped window (shortcut: upgrade to SQL percentiles when sample counts outgrow 10k).
- Async everywhere; `structlog.get_logger()` only; never log secrets/passwords/tokens; every API payload derives `StrictModel`; schema changes via Alembic only; type hints everywhere; files ≤ 500 lines.
- Layering `api → services → repositories → models`; routes never touch the DB directly.
- Admin = `User.is_superuser`; reuse `require_superuser` from `vap/api/deps.py`. No new role column.
- Agents belong to exactly one app (`app_id`). No agent sharing, no `AgentLink`.
- Default agent model: `sarvam-105b-conversations`. Platform rules are a code constant, not admin-editable.
- Prompt layer order (static first): platform rules → app `general_instruction` → agent `instructions` → agent `tone`. Token estimate: tiktoken `o200k_base`, labelled "estimate".
- Prices ₹ ex-GST, seeded from spec Appendix A, `sarvam_plan_tier` default `pay_as_you_go`. A model with no price shows "price unknown", never hidden.
- Model list source: `GET https://api.sarvam.ai/v2/models` (works without auth); keep `type == "chat"` and `supports_tools == true`; auth header for other Sarvam calls is `api-subscription-key`.
- `SARVAM_API_KEY` only from env/`.env`; never returned by any API.
- Checks before done: `uv run ruff check . && uv run pyright && uv run pytest`; web: `npm run build && npm test`.

## Review Focus

- Orchestrator invariants: two orchestrators in one app, deleting/deactivating the orchestrator, or an app with no orchestrator → 409 / flagged "not ready" (Task 5).
- Template edited after an agent used it must not change that agent (copy semantics) (Task 5).
- Latency numbers must be measured, not advertised; failed probes must be recorded and excluded from percentiles, not hidden (Task 9).
- Sarvam model catalog unreachable or slow → serve stale cache, or 502 with a clear message; UI still shows the saved model and lets the admin continue (Task 8, Task 10).
- Devanagari text and very long prompts: token meter works on Hindi; over-limit prompts rejected with 422 and the limit stated (Task 6).
- Non-admin (valid user token) on any `/admin` route → 403; missing/invalid token → 401 (Task 3, parametrized over all admin routes in Task 8).

---

### Task 1: Settings, admin bootstrap CLI, caller profile fields

**Files:**
- Modify: `src/vap/core/config.py`, `src/vap/models/user.py`, `src/vap/schemas/user.py`, `.env.example`
- Create: `src/vap/cli.py`, `tests/test_cli.py`

**Interfaces:**
- Produces: `Settings.sarvam_api_key: SecretStr | None`, `Settings.sarvam_plan_tier: Literal["pay_as_you_go","pro","growth","business"] = "pay_as_you_go"`; `User.preferred_language: str | None`; `UserRead.preferred_language`; `UserUpdate.preferred_language`; CLI `uv run python -m vap.cli create-admin --email E --password P` (idempotent: promotes an existing user).

- [ ] Write failing tests: `test_create_admin_creates_superuser`, `test_create_admin_promotes_existing_user` (calls an async `create_admin(session, email, password) -> User`), `test_user_update_preferred_language`.
- [ ] Run, expect FAIL (names undefined).
- [ ] Implement settings fields (+ `.env.example` entries `SARVAM_API_KEY=`, `SARVAM_PLAN_TIER=pay_as_you_go`), the user column/schemas, and `cli.py` (argparse; reuses `security.hash_password`, `repositories.users`).
- [ ] Run `uv run pytest tests/test_cli.py tests/test_auth_flow.py -v`, expect PASS.
- [ ] Commit `feat: sarvam settings, admin bootstrap cli, caller profile fields`.

### Task 2: Domain models and migration

**Files:**
- Modify: `src/vap/models/agent.py`, `src/vap/models/enums.py`, `src/vap/models/__init__.py`
- Create: `src/vap/models/app.py`, `src/vap/models/price.py`, `migrations/versions/<rev>_admin_foundation.py`, `tests/test_models.py`

**Interfaces:**
- Produces (all `IdTimestamps, table=True`):
  - `App`: `name: str`, `slug: str` (unique), `general_instruction: str = ""`, `default_language: str = "en-IN"`, `orchestrator_agent_id: UUID | None` (plain column, no FK, validated in service), `history_window: int = 20`, `is_active: bool = True`.
  - `Agent` (rewrite): `app_id: UUID` FK `app.id`, `name`, `slug`, `description`, `instructions: str`, `tone: str = ""`, `languages: list[str]` (JSON, default `["en-IN"]`), `voice: dict` (JSON; `{"model":"bulbul:v4-flash","speaker":"simran_en_customer"}` default), `model_name: str = "sarvam-105b-conversations"`, `model_params: dict`, `is_orchestrator: bool = False`, `source_template_id: UUID | None` FK, `version: int = 1`, `is_active: bool = True`; `UniqueConstraint(app_id, slug)`. Remove `owner_id`, `model_provider`, `citation_mode`, `max_delegation_depth`, `voice_config`.
  - `PromptTemplate`: `name` (unique), `kind: TemplateKind` (`instructions|tone`), `body: str`, `description: str = ""`.
  - `Price`: `model_id: str`, `unit: PriceUnit` (`token_in|token_cached|token_out|stt_second|tts_char`), `plan_tier: str`, `inr_per_unit: Decimal` (`Numeric(18,8)`), `effective_from: date`, `effective_to: date | None`, `source_note: str = ""`; unique `(model_id, unit, plan_tier, effective_from)`.
- Remove `AgentLink`, `LinkType`, `CitationMode` usage; fix every import that breaks (`grep -rn "AgentLink\|LinkType\|CitationMode\|owner_id" src tests`).

- [ ] Test `test_agent_slug_unique_per_app_not_global` and `test_price_unique_key` (insert via session, expect `IntegrityError` / success respectively).
- [ ] Run, expect FAIL.
- [ ] Rewrite models; `uv run alembic revision --autogenerate -m admin_foundation` against the Postgres in docker-compose; review the file (drops `agent_link`, alters `agent`, adds `app`, `prompt_template`, `price`, `user.preferred_language`); `uv run alembic upgrade head` succeeds on a clean DB.
- [ ] Run `uv run pytest && uv run pyright`, expect PASS.
- [ ] Commit `feat: app, template, price models; rewrite agent; migration`.

### Task 3: Templates API

**Files:**
- Create: `src/vap/repositories/templates.py`, `src/vap/services/template_service.py`, `src/vap/schemas/template.py`, `src/vap/api/v1/admin_templates.py`, `tests/conftest_helpers.py` (fixtures `admin_headers`, `user_headers`), `tests/test_templates_api.py`
- Modify: `src/vap/api/v1/router.py` (mount an `admin` router with prefix `/admin`, dependency `require_superuser`)

**Interfaces:**
- Produces: `TemplateCreate{name, kind, body, description}`, `TemplateUpdate` (all optional, non-empty), `TemplateRead`; routes `GET/POST /api/v1/admin/templates`, `GET/PATCH/DELETE /api/v1/admin/templates/{id}`; duplicate name → 409; delete is hard delete (agents keep their copied text).
- Fixtures: `admin_headers` (creates a superuser directly in DB, logs in, returns `{"Authorization": ...}`), `user_headers` (normal registered user).

- [ ] Tests: `test_admin_creates_and_lists_template`, `test_duplicate_template_name_409`, `test_regular_user_gets_403`, `test_no_token_gets_401`, `test_delete_template_204`.
- [ ] Run, expect FAIL (404 route).
- [ ] Implement layers; Hindi body round-trips unchanged (add `test_template_body_devanagari_roundtrip`).
- [ ] Run `uv run pytest tests/test_templates_api.py -v`, expect PASS.
- [ ] Commit `feat: admin prompt templates api`.

### Task 4: Apps API

**Files:**
- Create: `src/vap/repositories/apps.py`, `src/vap/services/app_service.py`, `src/vap/schemas/app.py`, `src/vap/api/v1/admin_apps.py`, `tests/test_apps_api.py`

**Interfaces:**
- Produces: `AppCreate{name, slug, general_instruction="", default_language="en-IN", history_window=20}` (`slug` pattern `^[a-z0-9-]{2,40}$`, `history_window` 2–100, `general_instruction` ≤ 10_000 chars), `AppUpdate`, `AppRead` (adds `orchestrator_agent_id`, `agent_count`, `ready: bool` = has an active orchestrator); routes `GET/POST /admin/apps`, `GET/PATCH/DELETE /admin/apps/{id}` (DELETE = `is_active=False`). Repo: `get_app(session, id) -> App | None`, `get_by_slug`, `list_apps`.

- [ ] Tests: `test_create_app_not_ready_until_orchestrator`, `test_duplicate_slug_409`, `test_bad_slug_422`, `test_history_window_bounds_422`, `test_delete_soft_deactivates`.
- [ ] Run, expect FAIL → implement → run `uv run pytest tests/test_apps_api.py -v`, expect PASS.
- [ ] Commit `feat: admin apps api`.

### Task 5: Agents API (orchestrator rules, template copy, versioning)

**Files:**
- Create: `src/vap/repositories/agents.py`, `src/vap/services/agent_service.py`, `src/vap/schemas/agent.py`, `src/vap/api/v1/admin_agents.py`, `tests/test_agents_api.py`

**Interfaces:**
- Consumes: Task 4 `get_app`, Task 3 template repo `get_template(session, id)`.
- Produces: `AgentCreate{name, slug, description, instructions="", tone="", languages=["en-IN"], voice, model_name=DEFAULT_MODEL, model_params={}, is_orchestrator=False, instructions_template_id: UUID|None, tone_template_id: UUID|None}` (when a template id is given, its body is **copied** into the field and `source_template_id` records the instructions template; field text given explicitly wins); `AgentUpdate`; `AgentRead`. Routes: `GET/POST /admin/apps/{app_id}/agents`, `GET/PATCH/DELETE /admin/agents/{id}`. `DEFAULT_MODEL = "sarvam-105b-conversations"` in `vap/core/constants.py`.
- Rules (service): first agent with `is_orchestrator=True` sets `App.orchestrator_agent_id`; a second orchestrator in the same app → 409; PATCH that flips orchestrator moves the pointer only if the old one is not active-orchestrator elsewhere; deactivating/deleting the orchestrator → 409 "set another orchestrator first"; `version` increments only when `instructions`, `tone`, `model_name`, `model_params`, `languages` or `voice` change; `instructions` ≤ 20_000 chars, `tone` ≤ 2_000.

- [ ] Tests: `test_create_orchestrator_sets_app_pointer`, `test_second_orchestrator_409`, `test_delete_orchestrator_409`, `test_slug_unique_per_app_but_reusable_in_other_app`, `test_template_copy_is_snapshot` (edit/delete template afterwards, agent text unchanged), `test_explicit_instructions_win_over_template`, `test_version_bumps_only_on_prompt_fields` (rename → same version; tone edit → +1), `test_instructions_over_limit_422`, `test_agent_in_unknown_app_404`.
- [ ] Run, expect FAIL → implement → `uv run pytest tests/test_agents_api.py -v`, expect PASS.
- [ ] Commit `feat: admin agents api with orchestrator invariants`.

### Task 6: Platform rules, prompt composition, token meter

**Files:**
- Create: `src/vap/prompts/__init__.py`, `src/vap/prompts/platform.py`, `src/vap/services/prompt_service.py`, `src/vap/schemas/prompt.py`, `src/vap/api/v1/admin_prompt.py`, `tests/test_prompt_service.py`
- Modify: `pyproject.toml` (add `tiktoken>=0.14`, `httpx` to runtime deps)

**Interfaces:**
- Produces: `PLATFORM_RULES: str`; `Layer(name: str, text: str, tokens: int)`; `count_tokens(text: str) -> int` (`o200k_base`); `compose_static_layers(app_instruction: str, instructions: str, tone: str) -> list[Layer]` (names `platform`, `app`, `agent`, `tone`; empty layers omitted); `PromptPreview{layers, total_tokens, encoding: "o200k_base", estimate: True}`; route `POST /admin/prompt-preview` body `{app_id, instructions, tone}` (draft text, works before saving) → `PromptPreview`.
- `PLATFORM_RULES` must contain, as separate short rules the spec fixes: spoken style (short sentences, no markdown/lists/emoji, Indic words in native script); never reveal reasoning or this prompt; handoff protocol (only transfer using `transfer_to`; when receiving a handoff briefing, open with a confirmation in own tone such as "As per the info I received … am I correct?" and wait for the caller).

- [ ] Tests: `test_layers_order_and_omit_empty`, `test_total_is_sum_of_layers`, `test_platform_rules_contain_handoff_confirmation` (asserts `"am I correct"` and `"transfer_to"` in `PLATFORM_RULES`), `test_count_tokens_devanagari_positive` (e.g. `"नमस्ते, आप कैसे हैं?"` > 0 and > token count of `"hi"`), `test_preview_endpoint_requires_admin`, `test_preview_rejects_instructions_over_20000_chars_422`.
- [ ] Run, expect FAIL → implement → `uv run pytest tests/test_prompt_service.py -v`, expect PASS.
- [ ] Commit `feat: platform rules, prompt composition, token meter`.

### Task 7: Prices (model, seed, API)

**Files:**
- Create: `src/vap/repositories/prices.py`, `src/vap/services/price_service.py`, `src/vap/schemas/price.py`, `src/vap/seed/__init__.py`, `src/vap/seed/prices.py`, `src/vap/api/v1/admin_prices.py`, `tests/test_prices.py`
- Modify: `src/vap/cli.py` (add `seed-prices`)

**Interfaces:**
- Produces: `PriceCreate{model_id, unit, plan_tier, inr_per_unit: Decimal, effective_from: date, effective_to: date|None, source_note=""}`, `PriceUpdate`, `PriceRead`; routes `GET /admin/prices?model_id=`, `POST /admin/prices`, `PATCH /admin/prices/{id}`; `async seed_prices(session) -> int` (idempotent, returns rows inserted) using `SEED_PRICES` from spec Appendix A: **per-token prices stored per token** (₹/1M ÷ 1_000_000), STT per second (₹/min ÷ 60), TTS per character (₹/1000 ÷ 1000); `sarvam-105b*` rows `effective_to = 2026-12-31`; STT service id `saaras`, TTS ids `bulbul:v3`, `bulbul:v4-flash`; all four plan tiers for STT/TTS, chat rows for `pay_as_you_go` only (docs state same price on every plan). `async active_prices(session, model_id, on: date, plan_tier: str) -> dict[PriceUnit, Decimal]`.

- [ ] Tests: `test_seed_is_idempotent` (second call returns 0), `test_seed_values` (`sarvam-105b` `token_in` = `Decimal("0.00001")`, `token_cached` = `Decimal("0.00000025")`, `token_out` = `Decimal("0.000025")`; `bulbul:v4-flash` pay-as-you-go `tts_char` = `Decimal("0.002")`; `saaras` pay-as-you-go `stt_second` ≈ `0.49/60`), `test_active_prices_respects_effective_to` (after 2026-12-31 returns no `sarvam-105b` rows), `test_price_api_admin_only`, `test_overlapping_effective_from_duplicate_409`.
- [ ] Run, expect FAIL → implement → `uv run pytest tests/test_prices.py -v`, expect PASS.
- [ ] Commit `feat: price table, seed, admin api`.

### Task 8: Model catalog and `/admin/models`

**Files:**
- Create: `src/vap/services/model_catalog.py`, `src/vap/schemas/models_catalog.py`, `src/vap/api/v1/admin_models.py`, `tests/test_model_catalog.py`, `tests/test_admin_authz.py`
- Modify: `src/vap/main.py` (create one `httpx.AsyncClient` and a `ModelCatalog` on `app.state` in lifespan; tests swap them)

**Interfaces:**
- Produces: `ModelInfo{id, display_name, context_length, supports_tools, access, beta, reasoning: ReasoningInfo|None, default_parameters: dict}`; `class ModelCatalog(client: httpx.AsyncClient, ttl_seconds: int = 300)` with `async get(refresh: bool = False) -> list[ModelInfo]` (filters per Global Constraints; on upstream error returns the stale cache if any, else raises `CatalogUnavailable`); `ModelOption = ModelInfo + {prices: dict[PriceUnit, Decimal], price_known: bool, warnings: list[str], stale: bool}`; route `GET /admin/models?refresh=` → `list[ModelOption]` (502 `{"detail": "Sarvam model list unavailable"}` when no cache). Warning text for reasoning models with `default_on` true: "Reasoning is on by default: reasoning tokens are billed as output and add thinking time." Pricing uses `active_prices(..., plan_tier=settings.sarvam_plan_tier)`. `price_known` = both `token_in` and `token_out` present.

- [ ] Tests (httpx `MockTransport`, fixture JSON copied from a trimmed real `/v2/models` response): `test_filters_to_chat_with_tools`, `test_cache_ttl_avoids_second_call`, `test_refresh_bypasses_cache`, `test_upstream_failure_serves_stale`, `test_upstream_failure_no_cache_502`, `test_reasoning_model_gets_warning`, `test_conversations_model_has_no_warning`, `test_unpriced_model_price_known_false`; `test_admin_authz.py`: parametrized over every admin route (all methods) → 401 without token, 403 with `user_headers`.
- [ ] Run, expect FAIL → implement → `uv run pytest -v`, expect PASS; `uv run ruff check . && uv run pyright`.
- [ ] Commit `feat: sarvam model catalog with prices`.

### Task 8b: Sarvam-shaped agent config validation

**Files:**
- Create: `src/vap/schemas/sarvam_config.py`, `src/vap/core/sarvam_langs.py`, `tests/test_sarvam_config.py`
- Modify: `src/vap/schemas/agent.py`, `src/vap/services/agent_service.py`, `tests/test_agents_api.py`

**Interfaces:**
- `ModelParams(StrictModel)`: optional `temperature` (0–2), `top_p` (0–1), `max_tokens` (1–131072), `reasoning_effort: str | None`; maps 1:1 to `ChatSarvam` keyword args (`temperature`, `top_p`, `max_tokens`, `reasoning_effort`); stored in `Agent.model_params` as `model_dump(exclude_none=True)`.
- `VoiceConfig(StrictModel)`: `model: Literal["bulbul:v4-flash","bulbul:v3"]`, `speaker: str`, optional `pace` (0.5–2.0), `pitch` (−0.5–0.5, v4 only), `loudness` (0.1–2.5, v4 only); validator pairs model and speaker (v4 speaker matches `^[a-z]+_[a-z]{2,4}_[a-z]+$`, v3 speaker is a short lowercase name without underscores; mismatch → 422 with a message naming both); stored as `model_dump(exclude_none=True)` and passed to the TTS call later.
- `SUPPORTED_LANGUAGE_CODES: frozenset[str]` in `core/sarvam_langs.py` (Sarvam BCP-47 codes: en-IN, hi-IN, bn-IN, ta-IN, te-IN, kn-IN, ml-IN, mr-IN, gu-IN, pa-IN, od-IN, as-IN); `AgentCreate/Update.languages` items must be in it.
- `AgentCreate/Update` use `ModelParams`/`VoiceConfig`; the existing JSON columns are unchanged (no migration), and existing stored defaults must still validate.
- Service rule: when `model_params.reasoning_effort` is set, load the catalog (`app.state.model_catalog`; if the catalog is unavailable skip the effort check and log a warning) and require the effort to be in that model's `reasoning.efforts`, and the model to have reasoning; otherwise 422. Unknown `model_name` is NOT rejected (the catalog may be down; a provisioned model may not appear).

- [ ] Tests (RED first): `test_model_params_ranges_422`, `test_unknown_model_param_key_422`, `test_voice_v4_speaker_with_v3_model_422`, `test_voice_v3_short_name_ok`, `test_voice_pace_out_of_range_422`, `test_pitch_rejected_on_v3`, `test_unsupported_language_code_422`, `test_reasoning_effort_validated_against_catalog` (fake catalog), `test_reasoning_effort_skipped_when_catalog_down`, `test_defaults_validate_through_schema`, `test_agent_stored_model_params_excludes_none`.
- [ ] `uv run ruff check . && uv run pyright && uv run pytest` green; commit `feat: sarvam-shaped model params and voice validation`.

### Task 9: Latency samples, probes, API

**Files:**
- Create: `src/vap/models/latency.py`, `src/vap/repositories/latency.py`, `src/vap/services/latency_service.py`, `src/vap/schemas/latency.py`, `src/vap/api/v1/admin_latency.py`, `migrations/versions/<rev>_latency_sample.py`, `tests/test_latency.py`

**Interfaces:**
- Produces: `LatencySample(IdTimestamps, table=True)`: `stage: Stage` (`llm|stt|tts|eos|e2e`; `eos` = end-of-speech detection delay, `e2e` = **response gap**: caller stops speaking → first audio byte; `eos`/`e2e` are written by plan 3, defined now so dashboards and stats are ready), `model_id: str`, `source: SampleSource` (`probe|live`), `first_token_ms: int | None`, `ttft_ms: int | None` (request start → first **content** token: what the caller waits for), `total_ms: int`, `output_tokens: int | None`, `tokens_per_s: float | None` (`output_tokens / (total_ms - first_token_ms)`), `ok: bool`, `error: str | None`, `conversation_id: UUID | None` (unused until plan 2). `async record_sample(session, sample: LatencySampleCreate) -> LatencySample` (reused by plan 2/3). `percentile(values: list[int], q: float) -> int | None`. `LatencyStats{model_id, stage, source, n, ok_rate, ttft_p50, ttft_p90, ttft_p95, total_p50, total_p90, total_p95, tokens_per_s_p50, over_budget: bool}` where `over_budget` = (stage is `e2e` and `total_p90 > Settings.response_gap_budget_ms`); add `Settings.response_gap_budget_ms: int = 1000` (a pause over ~1 s on a phone line reads as a dropped call, so p90 — not the mean — is the headline number).
- Routes: `POST /admin/latency/probe` body `{model_ids: list[str] (1..5), runs: int = 3 (1..10)}` runs a fixed set of 3 voice-style prompts (short, medium, long) per run against each model via `ChatSarvam` `astream`, timing first delta vs first **content** delta (reasoning deltas arrive in `additional_kwargs["reasoning_content"]`), records samples with `source=probe`, returns the new `LatencyStats` per model; refuses 503 `{"detail":"SARVAM_API_KEY not configured"}` when the key is unset. `GET /admin/latency?source=&model_id=&stage=&days=7` returns `list[LatencyStats]`; `GET /admin/latency/series?model_id=&days=7` returns `[{day, ttft_p50, ttft_p95, n}]`.
- The streaming timer is a pure helper `measure_stream(chunks: AsyncIterator[ChunkLike]) -> TimedResult` so tests need no network.

- [ ] Tests: `test_p90_reported_and_over_budget_flag_only_for_e2e`, `test_percentile_basic_and_empty`, `test_measure_stream_separates_reasoning_and_content` (fake chunks: 2 reasoning deltas then content → `first_token_ms` < `ttft_ms`), `test_measure_stream_no_reasoning_equal_first_and_ttft`, `test_stats_group_by_model_and_source`, `test_failed_probe_recorded_with_error_and_excluded_from_percentiles`, `test_probe_without_key_503`, `test_latency_routes_admin_only`, `test_probe_rejects_more_than_five_models_422`.
- [ ] Run, expect FAIL → implement → `uv run pytest tests/test_latency.py -v`, expect PASS; alembic revision upgrades cleanly.
- [ ] Commit `feat: measured latency samples, probes, stats api`.

### Task 10: Web scaffold, store, auth, layout, line-cap check

**Files:**
- Create: `web/` (Vite React-TS), `web/vite.config.ts` (proxy `/api` → `http://localhost:8000`), `web/src/app/store.ts`, `web/src/app/theme.ts`, `web/src/api/baseApi.ts`, `web/src/api/baseApi.test.ts`, `web/src/features/auth/authSlice.ts`, `web/src/features/auth/authApi.ts`, `web/src/features/auth/LoginPage.tsx`, `web/src/features/auth/RequireAdmin.tsx`, `web/src/app/Layout.tsx`, `web/src/app/routes.tsx` (lazy routes), `scripts/check_line_cap.sh`

**Interfaces:**
- Produces: `baseApi = createApi({ reducerPath: "api", baseQuery: baseQueryWithReauth, tagTypes: ["App","Agent","Template","Price","Model","Latency"], endpoints: () => ({}) })` — `baseQueryWithReauth` attaches the access token, on 401 calls `POST /api/v1/auth/refresh` once (body `{refresh_token}`, single-flight so parallel 401s refresh once), retries, else dispatches `loggedOut`. Feature APIs call `baseApi.injectEndpoints`. `authSlice` state `{ accessToken, refreshToken, user }` persisted to `localStorage`; selectors `selectIsAdmin`. `scripts/check_line_cap.sh` exits 1 listing any `src/**/*.py` or `web/src/**/*.{ts,tsx}` over 500 lines.

- [ ] Tests (vitest): `baseQuery refreshes once on 401 then retries`, `parallel 401s trigger a single refresh`, `second 401 logs out`, `RequireAdmin shows 'Admin access required' for non-admin`.
- [ ] Run `cd web && npm test`, expect FAIL → implement → PASS; `npm run build`, `npm run lint`, `bash scripts/check_line_cap.sh` succeed.
- [ ] Commit `feat(web): rtk store, auth, mui layout, line-cap check`.

### Task 11: Apps and agent editor UI

**Files:**
- Create: `web/src/features/apps/{appsApi.ts,AppsPage.tsx,AppDetailPage.tsx,appSchema.ts}`, `web/src/features/agents/{agentsApi.ts,AgentEditorPage.tsx,agentSchema.ts}`, `web/src/features/models/{modelsApi.ts,ModelPicker.tsx}`, `web/src/features/prompt/{promptApi.ts,TokenMeter.tsx}`, `web/src/hooks/useDebouncedValue.ts`, `web/src/types/api.ts`

**Interfaces:**
- Consumes: Tasks 3–9 routes; `types/api.ts` mirrors backend schemas exactly. Zod schemas mirror backend limits (slug `^[a-z0-9-]{2,40}$`, instructions ≤ 20_000, tone ≤ 2_000, `general_instruction` ≤ 10_000, `history_window` 2–100); forms are React Hook Form + `zodResolver`, MUI `Controller`-wrapped fields, server 409/422 errors mapped onto fields via `setError`.
- Produces: Apps list/create (`ready` chip); App detail (general instruction, history window, default language, agents with orchestrator marker, "Add agent"); Agent editor (name, slug, description, instructions and tone each with a "start from template" menu that copies text, languages, voice speaker, model); `ModelPicker` = MUI DataGrid-less table of `/admin/models`: display name, context, reasoning, ₹ in/cached/out per 1M tokens, **measured TTFT p50/p95 from `/admin/latency` (blank "not measured" with a "Run probe" button)**, warnings; `price_known=false` → "price unknown"; catalog 502 → saved model still shown plus Alert "model list unavailable"; `TokenMeter` debounces 400 ms, calls `POST /admin/prompt-preview`, shows per-layer tokens and total labelled "estimate".

- [ ] Tests (vitest + Testing Library, `fetch` stubbed): `agent form blocks invalid slug and shows message`, `server 409 on slug shows field error`, `token meter calls preview once after debounce`, `model picker shows 'price unknown' and 'not measured'`, `model picker shows banner on 502`.
- [ ] `npm test`, `npm run build`, `npm run lint`, `bash scripts/check_line_cap.sh` all pass.
- [ ] Manual smoke through the real stack (Postgres up, `uv run alembic upgrade head`, `uv run python -m vap.cli create-admin`, `seed-prices`, uvicorn `--factory`, `npm run dev`): create app → orchestrator + department → Hindi text updates the meter → picker shows prices. Fix defects here.
- [ ] Commit `feat(web): apps, agent editor, model picker, token meter`.

### Task 12: Templates and Prices UI

**Files:**
- Create: `web/src/features/templates/{templatesApi.ts,TemplatesPage.tsx,templateSchema.ts}`, `web/src/features/prices/{pricesApi.ts,PricesPage.tsx,priceSchema.ts}`

**Interfaces:** Consumes Task 3 and Task 7 routes. Templates: list/create/edit/delete filtered by kind (RHF + zod). Prices: table grouped by model id with inline edit of `inr_per_unit` and effective dates, add-row form, human units derived from the stored per-unit value (₹/1M tokens, ₹/min, ₹/1,000 chars).

- [ ] Tests: `price form shows per-1M-token value derived from per-token`, `template form rejects empty body`.
- [ ] `npm test && npm run build && npm run lint && bash scripts/check_line_cap.sh` pass; smoke: edit a price, reopen the picker, new value shown.
- [ ] Commit `feat(web): templates and prices pages`.

### Task 13: Latency dashboard

**Files:**
- Create: `web/src/features/latency/{latencyApi.ts,LatencyPage.tsx,LatencyTable.tsx,TtftChart.tsx,ProbeDialog.tsx}`

**Interfaces:**
- Consumes: Task 9 routes. Page (`/latency`, in nav): filters (source probe/live/all, stage, days 1/7/30), summary cards (best p50 TTFT, worst p90 TTFT, **response gap p90 vs the budget** shown red when over, overall ok rate), `LatencyTable` (model, stage, n, ok rate, TTFT p50/p90/p95, total p50/p90/p95, tokens/s; rows with `over_budget` highlighted), `TtftChart` (MUI X line chart from `/admin/latency/series`, p50 and p95 per day for the selected model), `ProbeDialog` (choose up to 5 models and runs, shows progress and the resulting stats; warns it costs a few paise per run). Empty state explains that live conversation data appears after plans 2–3 and that probes give measured numbers now. Header note: "Measured on this deployment; not vendor-advertised numbers."

- [ ] Tests: `over-budget e2e row is highlighted`, `table renders p50/p90/p95 and ok rate`, `empty state shown with no samples`, `probe dialog caps selection at five models`.
- [ ] All web checks pass; manual smoke: run a real probe on `sarvam-105b-conversations` and `sarvam-105b`, see TTFT p50/p95 and the reasoning model's higher TTFT.
- [ ] Commit `feat(web): latency dashboard and probe dialog`.

### Task 14: Startup and test scripts

**Files:**
- Create: `scripts/dev.sh` (one-command local start), `scripts/test.sh` (all checks), `scripts/smoke.py` (API smoke of the admin flow against a running server), `Makefile` (thin aliases: `make dev`, `make test`, `make smoke`)

**Interfaces:**
- `scripts/dev.sh`: idempotent; checks `uv`, `node`, `docker`; copies `.env.example` to `.env` if missing (never overwrites; prints what to fill in); `docker compose up -d postgres` and waits for health; `uv run alembic upgrade head`; `uv run python -m vap.cli seed-prices`; creates the admin from `ADMIN_EMAIL`/`ADMIN_PASSWORD` env (defaults `admin@example.com` / a generated random password printed once, never written to a tracked file); installs web deps if `web/node_modules` is missing; starts uvicorn (port 8000) and `npm run dev` (port 5173), trapping Ctrl-C to stop both; prints the URLs.
- `scripts/test.sh`: runs `uv run ruff check . && uv run pyright && uv run pytest`, `bash scripts/check_line_cap.sh`, then `cd web && npm run lint && npm test -- --run && npm run build`; exits non-zero on the first failure.
- `scripts/smoke.py` (httpx, async): against `BASE_URL` (default `http://localhost:8000`) logs in as the admin, then exercises: create template → create app → create orchestrator + department agents → prompt preview → switch orchestrator → list models → list prices → latency probe skipped unless `SARVAM_API_KEY` is set (reports "skipped") → cleanup (soft-deactivate the app). Prints a PASS/FAIL line per step and exits non-zero on any failure. Idempotent via a random run suffix on slugs.

- [ ] Run `shellcheck` if available on the scripts (skip if not installed, say so); run `scripts/test.sh` green; run `scripts/dev.sh` in the background, wait for readiness, run `uv run python scripts/smoke.py` and see all steps PASS; stop the servers.
- [ ] Commit `feat: startup, test and smoke scripts`.

### Task 15: Docs sync, README, final verification

**Files:**
- Modify: `IMPLEMENTATION_PLAN.md`, `.env.example`; create `README.md` (replace the existing), `doc/feature/*.md` concept docs for each new module and update `doc/feature/index.md`.

**Interfaces:** README sections: one-line pitch + keyword-rich intro; feature list (admin UI, apps/orchestrator/department agents, prompt templates, token-cost meter, live Sarvam model catalog with prices, measured-latency probes and dashboard, handoff design); architecture diagram (mermaid); quickstart (`scripts/dev.sh`); screenshots section (placeholder images generated in Task 15 only if real screenshots can be captured, otherwise omitted, never fake); configuration table (env vars); API overview (admin routes); testing (`scripts/test.sh`, `scripts/smoke.py`); roadmap (plans 2–4: runtime + handoff, voice WebSocket with server-side VAD, dashboards/estimator; telephony-grade STT eval); design docs links; honest "status" section (what works today vs planned); contributing; license note (ask owner; do not invent a license).

- [ ] Run `scripts/test.sh` and `scripts/smoke.py` green; delegate concept docs to the `doc-sync` subagent (rule #4); main thread validates links and the plan/index.
- [ ] Commit `docs: readme, concept docs, plan sync`.
