# Voice Runtime (Plan 2 of 3) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A logged-in user opens "Talk to this app" in the web UI, speaks through the browser mic, and holds a real-time voice conversation with the app's orchestrator. The orchestrator can hand off to department agents. Every turn is stored in Postgres with tokens, ₹ cost per stage and measured latency, and is traced in Langfuse.

**Architecture:** The browser streams PCM16 mono 16 kHz frames over one WebSocket (`/api/v1/ws/conversations`). The server runs a Silero VAD gate that forwards only speech (with pre-roll and hangover) to Sarvam realtime STT. A final transcript starts a transport-agnostic turn pipeline (an async generator): it builds layered prompts, runs a per-turn LangChain `create_agent` on `ChatSarvam`, drops reasoning, chunks content into sentences for Sarvam TTS and streams the audio back. A `CallSession` owns the turn task, so barge-in is a task cancel. Providers sit behind Protocols, with Sarvam adapters and stubs. Four spikes at the start fix the facts the adapters depend on.

**Tech Stack:** FastAPI/Starlette WebSocket, SQLModel + Alembic, `langchain` 1.x `create_agent` + `ToolCallLimitMiddleware`/`ModelCallLimitMiddleware`, `langchain-sarvam` `ChatSarvam`, `sarvamai` 0.1.50 (`AsyncSarvamAI`: `speech_to_text_realtime_streaming`, `text_to_speech_streaming`), `pysilero-vad` 3.4.1 (new dependency), tiktoken `o200k_base`, Langfuse 5.3, structlog; web: React 19, RTK Query, MUI, AudioWorklet, vitest.

**Spec:** `docs/superpowers/specs/2026-12-06-voice-agent-builder-design.md` (binding; read §6, §7, §8, §8a, §8b, §8c, §9, §10, §14 first). Prior plan for conventions: `docs/superpowers/plans/2026-12-06-admin-foundation.md`.

**Plan sequence (revised):** 1 Admin foundation (done) → **2 Voice runtime (this; replaces the old plans 2 and 3)** → 3 Dashboards + estimator → next: telephony-grade STT evaluation harness (8 kHz G.711 + noise + Hinglish/Tamil-English, WER and digit accuracy; spec §8c) and telephony.

**Spec deviations (user decisions, 2026-12-06):**
- **Voice only.** There is no text chat endpoint and no text chat UI. This overrides spec §8's "Plan 2's text chat streams `agent.text.delta` first" and the "admin test console shows both streams" line. The turn pipeline accepts text **internally only**, as a seam for tests and fake audio. It is never exposed as an endpoint or a UI. A client message of `{type:"text"}` gets `error{code:"unsupported"}` (pinned by a test in Task 13).
- `AgentRun` is reused as the per-turn record (`turn_id = agent_run.id`), as spec §5 allows. Handoffs get their own `handoff_event` table. `Conversation.channel` uses the existing `Channel.voice`, because adding `voice_ws` means a Postgres `ALTER TYPE` and buys nothing until telephony adds `phone`.
- Spec §9 lists a separate `usage` event. It is folded into `turn.done.usage`, which is one event carrying every stage.
- The spec's "keep reasoning text" agent toggle is deferred. Reasoning text is never stored and its token counts always are, which matches the spec's default-off behaviour.

**Working tree note:** `src/vap/seed/demo.py`, `tests/test_seed_demo.py`, and edits to `src/vap/cli.py` and `src/vap/services/agent_service.py` are uncommitted. Get them committed or stashed by the user before starting. No task here edits them.

## Global Constraints

From AGENTS.md §7 (verbatim):
1. Async everywhere (DB, HTTP, MCP). No sync I/O in request paths.
2. `structlog.get_logger()` only. No `print`, no bare `logging`. Never log passwords, tokens, secrets, raw audio.
3. Schema changes go through Alembic only (`uv run alembic revision --autogenerate`). No `create_all` outside tests.
4. Every API payload derives `StrictModel` (`src/vap/schemas/base.py`). Layering: `api → services → repositories → models`.
5. One deployment = one client (no tenant column). Admin (`User.is_superuser`) routes under `/api/v1/admin` manage apps/agents/templates/prices and see everything. End-user data (conversations, messages, usage) is filtered by `user_id`; only admin routes may read across users.
6. Secrets never in config JSON, logs or API responses.
7. Every future tool returns the `ToolOutput` envelope with sources (see Planned → Citations in `IMPLEMENTATION_PLAN.md`).
8. Type hints everywhere. Before finishing: `uv run ruff check . && uv run pyright && uv run pytest`.
9. `IMPLEMENTATION_PLAN.md` holds built state and the Planned list; move items from Planned to Components/Architecture as they ship.
10. Use `uv` for all dependency and run commands.

Plus, for this plan:
- No file over 500 lines (backend and `web/src`). `bash scripts/check_line_cap.sh` must pass.
- **Caller audio is never persisted or logged.** It is not stored in the DB (`message.audio_ref` is dropped), not written to files, and not sent to Langfuse. Utterance buffers are released once the final transcript arrives. Synthetic test fixtures are not caller audio.
- **Reasoning never reaches TTS or stored history.** This is enforced by structure: the chunker consumes only `content` deltas. Reasoning token counts are stored.
- Never pass `stream_options` to `ChatSarvam` or the Sarvam SDK (it is rejected, and that mistake broke the latency probe once). Usage arrives on a trailing empty-content chunk.
- Money is ₹ `Decimal` (`Numeric(18,8)`), computed from `price_service` rows with `plan_tier = Settings.sarvam_plan_tier`. An unknown price gives `cost_inr = None` and `price_known = false`, never 0. Every displayed ₹ value is labelled "computed".
- `DEFAULT_MODEL = "sarvam-105b-conversations"`. The STT model is `saaras:v4`, set explicitly. TTS is the per-agent `voice` (`bulbul:v4-flash` by default). Messages sent to TTS are under 500 chars.
- Hub-and-spoke handoff only: `transfer_to(target, issue_summary, announcement)` with `return_direct=True`.
- WebSocket auth uses the first message `{type:"auth", token, app_id}`. The token is **never** put in the URL.
- Langfuse never receives the caller's name (a placeholder is used) or audio. Logs carry ids, counts and milliseconds, never transcript text.
- Hermetic tests never touch the network. Every task that talks to Sarvam also ships a guarded live-check script under `scripts/live/`. It is opt-in with `VAP_LIVE=1`, has a hard spend cap via `scripts/live/_guard.py`, and never prints the key. Task 18 runs them all.
- Web: server state through RTK Query only. No `any`. One component per file. MUI only.
- Checks before done: `uv run ruff check . && uv run pyright && uv run pytest && bash scripts/check_line_cap.sh`; for web, `cd web && npm run lint && npm test -- --run && npm run build`.

## Review Focus

1. **Barge-in race.** Audio chunks that are already queued or in flight when the caller interrupts must not play: no binary frame after `audio.stop` for that turn (Task 12 `test_no_audio_yielded_after_cancel`, Task 15 `audio after audio.stop for the same turn is dropped`).
2. **Cost counted twice or not at all.** Reasoning tokens are a subset of output tokens and must not be billed again. A cancelled LLM stream never receives its usage chunk, so it must still record an estimated row. TTS bills chars sent, not chars played (Task 5 `test_reasoning_tokens_not_billed_twice`, Task 12 `test_cancelled_turn_records_llm_usage_once_estimated`).
3. **Handoff ping-pong.** Two agents transferring back and forth can loop. The rules: one handoff per turn (the incoming agent gets no `transfer_to` in that turn) and a conversation cap (Task 7 `test_no_transfer_tool_when_disabled`, Task 11 `test_handoff_cap_per_conversation_removes_transfer_tool`).
4. **Access token expiry mid-call** (15-minute TTL). A call longer than 15 minutes must refresh in-band or close with 4401. A refresh with another user's token is rejected (Task 13 `test_expired_token_without_refresh_closes_4401`, `test_refresh_with_other_users_token_rejected`).
5. **Caller name leaking into Langfuse** through prompts or transcripts. LangChain's Langfuse callback must not be attached; generations are written manually with redacted input (Task 11 `test_langfuse_payload_has_no_caller_name`).

Also pinned in their owning tasks: VAD clipping the first word (Task 3 pre-roll test), the agent hearing itself (Task 12 `test_echo_shorter_than_barge_in_min_does_not_interrupt`), Sarvam disconnecting mid-call (Task 10 reconnect tests), and runaway spend (Task 12 max-duration and Task 7 tool-cap tests).

---

### Task 1: Spike — Sarvam streaming TTS, live-check guard, speech fixtures

**Files:**
- Create: `scripts/live/__init__.py`, `scripts/live/_guard.py`, `tests/test_live_guard.py`, `scripts/spikes/tts_stream.py`, `scripts/spikes/make_fixtures.py`, `tests/fixtures/audio/en_account_16k.wav`, `tests/fixtures/audio/hi_greeting_16k.wav`, `docs/superpowers/spikes/tts-streaming.md`, `docs/superpowers/spikes/decisions.md`

**Interfaces:**
- Produces: `class SpendCapExceeded(Exception)`; `class SpendGuard(max_inr: Decimal, *, max_audio_s: float, max_tts_chars: int, max_llm_calls: int)` with `charge_stt(seconds: float) -> None`, `charge_tts(chars: int) -> None`, `charge_llm(calls: int = 1) -> None` (each raises `SpendCapExceeded` **before** the spend that would cross a cap; ₹ is tallied from the Appendix A pay-as-you-go prices), `spent_inr -> Decimal`; `require_live(check_name: str) -> str` (returns `SARVAM_API_KEY` only when `VAP_LIVE=1`, otherwise logs `SKIP <name>` and calls `sys.exit(0)`; the key is never printed or logged).
- Produces fixtures: PCM16 mono 16 kHz WAV, each 6 s or shorter, synthesized with Sarvam TTS REST. `en_account_16k.wav` = "My account number is four five seven two nine. I want to check my refund." with ~300 ms internal pauses. `hi_greeting_16k.wav` = "नमस्ते, मुझे अपने ऑर्डर के बारे में जानना है।". These are synthetic, not caller audio.
- Produces decisions in `decisions.md`, one line each, each with evidence and a fallback: **D-TTS-1** output codec and sample rate (expected `linear16` @ 24000 for the browser; fallback `linear16` @ 16000). **D-TTS-2** connection per turn vs per call, plus the measured connect ms. **D-TTS-3** whether `configure()` mid-connection switches speaker for a handoff (fallback: new socket per agent). **D-TTS-4** TTFB p50 over 5 sentences, and whether `flush()` forces synthesis of a sentence shorter than `min_buffer_size`. **D-TTS-5** barge-in: there is no cancel message, so measure what happens after closing mid-stream and how fast a reconnect is. **D-TTS-6** `send_completion_event=true` emits a `final` event per flush.

- [ ] Read the `sarvamai/text_to_speech_streaming/` source (`client.py` `connect(model, send_completion_event)`, `socket_client.py` `configure/convert/flush/ping`) and the Sarvam TTS streaming docs. Note the facts in the spike doc.
- [ ] Tests (RED): `test_guard_blocks_before_crossing_char_cap` (cap 100; `charge_tts(60)` ok, `charge_tts(50)` raises, tally unchanged), `test_guard_inr_tally_uses_tts_price` (1000 chars → `Decimal("2.00")`), `test_require_live_exits_zero_without_opt_in` (`SystemExit` with code 0 when `VAP_LIVE` is unset), `test_require_live_never_prints_key` (capsys does not contain the key value).
- [ ] Implement `_guard.py`. Run `uv run pytest tests/test_live_guard.py -v` and expect PASS.
- [ ] Write `make_fixtures.py` and `tts_stream.py` (both `require_live`; caps: ≤ 3000 TTS chars total, ≈ ₹6). Run `VAP_LIVE=1 uv run python scripts/spikes/make_fixtures.py`, then `tts_stream.py`. Record the measurements in `tts-streaming.md` and D-TTS-1..6 in `decisions.md`.
- [ ] Commit `spike: sarvam tts streaming facts, live guard, speech fixtures`.

### Task 2: Spike — Sarvam realtime STT

**Files:**
- Create: `scripts/spikes/stt_realtime.py`, `docs/superpowers/spikes/stt-realtime.md`; Modify: `docs/superpowers/spikes/decisions.md`

**Interfaces:**
- Consumes: Task 1 `SpendGuard`, `require_live`, fixtures.
- Produces decisions: **D-STT-1** whether partials are cumulative or deltas (the UI replaces either way). **D-STT-2** endpointing: compare `endpointing=manual` driven by our own `send_realtime_speech_start`/`send_realtime_speech_end` against `vad`, both with gated audio (speech plus 700 ms hangover only), and record the eos→final ms for each. Expected pick: manual. Fallback: `vad` plus `flush` on our eos. **D-STT-3** connection strategy: connect latency p50 over 5 connects; whether one connection survives several utterances with silence gaps under 60 s; behaviour at the 60 s idle close. Expected pick: lazy connect at speech start, keep warm, reconnect when closed. Fallback: one connection per utterance. **D-STT-4** billing basis: `session.end.audio_duration_s` for (a) speech only and (b) speech plus 3 s of silence. **D-STT-5** `sample_rate=8000` with the fixture decimated to 8 kHz: does it still produce a correct final? **D-STT-6** partial latency (first partial after speech onset) with `stream_type=fast` vs `balanced`.

- [ ] Read `sarvamai/speech_to_text_realtime_streaming/` (`connect(...)` params, the socket `send_realtime_*` methods, response types). Write the facts down first.
- [ ] Write `stt_realtime.py` with modes `--partials --endpointing --connect --billing --rate8k --stream-type`, each charging `SpendGuard` (cap ≤ 120 s audio total, ≈ ₹1). PCM is sent base64 in ~32 ms chunks paced in real time. The key goes in the `API-SUBSCRIPTION-KEY` header via the SDK.
- [ ] Run every mode with `VAP_LIVE=1`. Write `stt-realtime.md` (raw numbers and sample event JSON with text truncated) and D-STT-1..6.
- [ ] Commit `spike: sarvam realtime stt facts and decisions`.

### Task 3: Spike + build — Silero VAD gate

**Files:**
- Modify: `pyproject.toml` (`uv add pysilero-vad==3.4.1`), `src/vap/core/config.py`
- Create: `src/vap/voice/__init__.py`, `src/vap/voice/vad.py`, `tests/test_vad.py`, `docs/superpowers/spikes/vad.md`; Modify: `decisions.md`

**Interfaces:**
- Produces: `Settings.vad_threshold: float = 0.5`, `vad_preroll_ms: int = 400`, `vad_hangover_ms: int = 700`, `vad_min_speech_ms: int = 120`. `SpeechProb = Callable[[bytes], float]` (one frame → probability). `silero_prob() -> SpeechProb` (wraps `pysilero-vad`; frame size per **D-VAD-1**, expected 512 samples = 32 ms @ 16 kHz). `@dataclass(frozen=True) VadConfig(threshold, preroll_ms, hangover_ms, min_speech_ms, sample_rate: int = 16000)`. Event types `SpeechStarted(preroll: bytes, at_ms: int)`, `SpeechAudio(pcm: bytes)`, `SpeechEnded(at_ms: int, last_voice_ms: int)`, `VadEvent = SpeechStarted | SpeechAudio | SpeechEnded`. `class VadGate(config: VadConfig, prob: SpeechProb)` with `push(pcm: bytes) -> list[VadEvent]` (accepts any chunk size; reframes internally; `at_ms` is stream time derived from samples, so no wall clock), `in_speech: bool`, `speech_ms: int` (length of the current speech run, used for the barge-in minimum).
- The ring buffer keeps `preroll_ms` of audio. Speech ends after `hangover_ms` below threshold, and the hangover audio is still forwarded. `SpeechStarted` fires only after `min_speech_ms` above threshold, and those frames go into `preroll`.

- [ ] Confirm the install and the API (`uv run python -c "import pysilero_vad"`). Time 1000 frames. Record D-VAD-1 (frame size, ms per frame) in `vad.md` and `decisions.md`.
- [ ] Tests (RED). Use a fake `prob` scripted per frame index, except the last test: `test_silence_only_never_starts`, `test_start_includes_preroll_before_onset` (onset at frame 20 → `preroll` covers ≥ 400 ms before it: the clipping guard), `test_hangover_bridges_300ms_pause` (one start/end pair), `test_pause_longer_than_hangover_splits`, `test_reframes_arbitrary_chunk_sizes` (same events for 100-byte vs 4096-byte pushes), `test_forwarded_bytes_equal_preroll_speech_hangover`, `test_blip_shorter_than_min_speech_ignored`, `test_real_silero_detects_fixture_speech` (fixture padded with 1 s of silence → exactly one utterance; onset within 150 ms of the first non-silent sample).
- [ ] Implement. Run `uv run pytest tests/test_vad.py -v` and expect PASS.
- [ ] Commit `feat: silero vad gate with pre-roll and hangover`.

### Task 4: Spike — `create_agent` + `ChatSarvam` streaming, handoff, limits

**Files:**
- Create: `scripts/spikes/agent_stream.py`, `docs/superpowers/spikes/agent-stream.md`; Modify: `decisions.md`

**Interfaces:**
- Consumes: Task 1 guard (cap ≤ 25 LLM calls, `max_tokens=300`).
- Produces decisions: **D-LLM-1** which `astream(stream_mode=...)` yields `AIMessageChunk`s with `content` and `additional_kwargs["reasoning_content"]` deltas, checked on `sarvam-105b` and `-conversations`. **D-LLM-2** where usage lands in the agent stream (trailing empty-content chunk, default, **no `stream_options`**) and whether `usage_metadata.input_token_details.cache_read` / `output_token_details.reasoning` are populated. Fallback: reasoning = `output_tokens − count_tokens(content)`, flagged as an estimate. **D-LLM-3** `@tool(return_direct=True)` `transfer_to`: no second model call; the tool args arrive complete; what happens when the same step also calls another tool (factory.py exits only when ALL executed tools are `return_direct`). **D-LLM-4** invalid `target` with an `enum`/`Literal` args schema: is the loop continued with an error ToolMessage, or exited? **D-LLM-5** `ToolCallLimitMiddleware(run_limit=..., exit_behavior="continue")` gives the model a "limit reached" message rather than an exception; `thread_limit` without a checkpointer does not carry across separate `astream` calls (expected), so the per-conversation cap comes from our `tool_call` count. Also check that `ModelCallLimitMiddleware` exists. **D-LLM-6** `create_agent` build time p50 (if over 20 ms, cache on `(agent_id, version, roster_hash)`). **D-LLM-7** cancelling the consuming task mid-`astream` closes the HTTP stream with no leaked task or warning.

- [ ] Read `langchain/agents/factory.py` (return_direct path) and `middleware/tool_call_limit.py`, `model_call_limit.py`. Note the facts.
- [ ] Write `agent_stream.py` (one scenario per decision). Run it with `VAP_LIVE=1`. Record the findings in `agent-stream.md` and D-LLM-1..7.
- [ ] Commit `spike: agent streaming, handoff and limits facts`.

### Task 5: Conversation data model, migration, repositories, cost ledger

**Files:**
- Modify: `src/vap/models/conversation.py`, `src/vap/models/enums.py`, `src/vap/models/__init__.py`, `src/vap/core/constants.py`, `src/vap/services/price_service.py`, `src/vap/repositories/prices.py`
- Create: `src/vap/models/ledger.py`, `src/vap/repositories/conversations.py`, `src/vap/services/ledger_service.py`, `migrations/versions/<rev>_voice_runtime.py`, `tests/test_conversation_models.py`, `tests/test_ledger.py`

**Interfaces:**
- Produces models (all `IdTimestamps, table=True`):
  - `Conversation` gains `app_id: UUID` FK app, `active_agent_id: UUID` FK agent, `caller_ref: str` (user id now, phone number later), `ended_reason: str | None`, `duration_ms: int | None`, `handoff_count: int = 0`. `user_id` and `entry_agent_id` (= orchestrator) are kept. `channel = Channel.voice`.
  - `AgentRun` = the **turn**. It gains `index: int`, `kind: TurnKind` (`greeting|caller`), `interrupted: bool = False`, `eos_ms`, `stt_ms`, `llm_ttft_ms`, `tts_ttfb_ms`, `gap_ms: int | None`, `greet_ms: int | None` (greeting turn only: session start → first greeting audio byte). **User amendment (metrics):** the `Stage` enum gains `greet`; the migration must add it to the Postgres `latency_stage` type with `ALTER TYPE latency_stage ADD VALUE IF NOT EXISTS 'greet'` (run outside a transaction block; test upgrade/downgrade, downgrade may leave the value). Drop `parent_run_id` and `depth`.
  - `Message` gains `agent_id: UUID | None` FK, `interrupted: bool = False`, `language: str | None`, `input_tokens`, `output_tokens`, `reasoning_tokens: int | None`. **Drop `audio_ref`.** `run_id` is the turn id. Roles are `user|assistant` only (partials are never stored).
  - `HandoffEvent`: `conversation_id`, `run_id`, `from_agent_id`, `to_agent_id`, `issue_summary: str`, `announcement: str`, `confirmed: bool | None`.
  - `UsageEvent`: `conversation_id`, `run_id`, `agent_id: UUID | None`, `stage: Stage` (`stt|llm|tts` only, checked in the service), `model_id: str`, `input_tokens`, `cached_tokens`, `output_tokens`, `reasoning_tokens`, `audio_ms`, `chars: int = 0`, `latency_ms`, `ttft_ms: int | None`, `price_ids: list[str]` (JSON), `cost_inr: Decimal | None` (`Numeric(18,8)`), `estimated: bool`, `request_id: str | None`, `langfuse_trace_id: str | None`.
  - `ToolCall`: `conversation_id`, `run_id`, `agent_id`, `tool: str`, `args_hash: str`, `idempotency_key: str` (unique together with `conversation_id`), `status: str`, `result: dict | None` (JSON), `duration_ms: int`, `cached_hit: bool`.
- Produces repo `repositories/conversations.py`: `get_for_user(session, conversation_id: UUID, user_id: UUID) -> Conversation | None`, `get_any(session, conversation_id) -> Conversation | None` (admin only), `list_conversations(session, *, user_id: UUID | None, app_id: UUID | None, limit: int, offset: int) -> Sequence[Conversation]`, `recent_messages(session, conversation_id, limit: int) -> list[Message]` (oldest first), `next_turn_index(session, conversation_id) -> int`, `turn_bundle(session, conversation_id) -> TurnBundle` (messages, turns, usage, handoffs, tool calls).
- Produces constants: `STT_MODEL = "saaras:v4"`, `PRICE_MODEL_ID: dict[str, str] = {"saaras:v4": "saaras"}` (others map to themselves), `VAD_MODEL_ID = "silero-vad"`.
- Produces price helper: `active_price_rows(session, model_id: str, on: date, plan_tier: str) -> dict[PriceUnit, Price]` (`active_prices` is then rebuilt on top of it).
- Produces ledger: `@dataclass Units(input_tokens=0, cached_tokens=0, output_tokens=0, reasoning_tokens=0, audio_ms=0, chars=0)`; `compute_cost(stage: Stage, units: Units, prices: Mapping[PriceUnit, Decimal]) -> Decimal | None`. The LLM formula is `(input−cached)·token_in + cached·token_cached + output·token_out`, where reasoning ⊂ output and is never added again. STT is `audio_ms/1000 · stt_second`. TTS is `chars · tts_char`. Any required unit missing gives `None`. `@dataclass UsageRecord(conversation_id, run_id, agent_id, stage, model_id, units, estimated, latency_ms=None, ttft_ms=None, request_id=None)`; `async record_usage(session, settings: Settings, rec: UsageRecord) -> UsageEvent` (plan tier from settings, pins `price_ids`, flushes without committing); `sum_cost(events: Sequence[UsageEvent]) -> Decimal | None` (`None` if any event is unpriced).

- [ ] Tests (RED): `test_conversation_for_other_user_is_none`, `test_list_conversations_user_filter`, `test_recent_messages_window_oldest_first`, `test_tool_call_key_unique_per_conversation` (`IntegrityError`), `test_usage_cost_decimal_roundtrip`, `test_llm_cost_cached_tokens_billed_at_cached_rate` (in 1000, cached 400, out 50 on `sarvam-105b` → `600·0.00001 + 400·0.00000025 + 50·0.000025`), `test_reasoning_tokens_not_billed_twice` (out 300, reasoning 290 → equals out 300, reasoning 0), `test_stt_cost_from_audio_ms` (1500 ms on `saaras:v4` → `1.5 · Decimal("0.49")/60`), `test_tts_cost_per_char`, `test_unknown_price_gives_none_not_zero`, `test_price_ids_pinned_so_later_edit_keeps_cost`, `test_plan_tier_from_settings` (`pro` → STT 0.45/60), `test_sarvam_105b_unpriced_after_2026_12_31`, `test_sum_cost_none_if_any_unpriced`.
- [ ] Implement the models, repo and ledger. Fix every reference to the removed `audio_ref`, `parent_run_id` and `depth` (`grep -rn "audio_ref\|parent_run_id\|depth" src tests`).
- [ ] Run `docker compose up -d postgres`, `uv run alembic heads` (build on whatever head exists; do not hardcode a parent), `uv run alembic revision --autogenerate -m voice_runtime`, then review the diff. Check `alembic upgrade head`, `downgrade -1` and `upgrade head` on a clean DB.
- [ ] Run `uv run pytest tests/test_conversation_models.py tests/test_ledger.py -v && uv run pyright` and expect PASS.
- [ ] Commit `feat: conversation, turn, handoff, usage ledger and tool-call models`.

### Task 6: Runtime prompt layering, digit read-back rule, history window

**Files:**
- Modify: `src/vap/prompts/platform.py`, `tests/test_prompt_service.py`
- Create: `src/vap/services/runtime_prompt.py`, `tests/test_runtime_prompt.py`

**Interfaces:**
- Consumes: `compose_static_layers`, `count_tokens` (prompt_service); `Message` (Task 5).
- Produces: `PLATFORM_RULES` gains rule 5: "Whenever the caller gives a number, account id, phone number, date or amount, read the digits back in small groups and ask the caller to confirm before you act on it or pass it to a tool." `@dataclass(frozen=True) CallerContext(user_id: UUID, name: str | None, language: str)`; `@dataclass(frozen=True) HandoffBriefing(from_agent_name: str, issue_summary: str, recent_lines: list[str])`; `build_system_prompt(app: App, agent: Agent, caller: CallerContext, briefing: HandoffBriefing | None) -> PromptParts` where `PromptParts(text: str, static_tokens: int, caller_tokens: int, briefing_tokens: int)`. The order is platform → app → agent → tone → caller → briefing, and the static prefix is byte-identical across callers so Sarvam's cache applies. `history_messages(messages: Sequence[Message], window: int) -> list[BaseMessage]` keeps the last `window` user/assistant messages as `HumanMessage`/`AIMessage`.
- `GREETING_CUE = "The call has just connected. Greet the caller by name if known, in their preferred language, in one short sentence, and ask how you can help."` This is sent as the human input of the greeting turn and is never stored as a user message.

- [ ] Tests (RED): `test_platform_rules_require_digit_readback` (case-insensitive: `"read the digits back"` and `"confirm"`), `test_system_prompt_layer_order`, `test_static_prefix_identical_across_callers`, `test_briefing_present_only_when_given` (contains the issue summary and `"am I correct"` guidance), `test_caller_without_name_marked_unknown`, `test_history_window_keeps_last_n`, `test_history_excludes_partial_and_system`, `test_token_split_sums_to_count_of_text`.
- [ ] Implement. Run `uv run pytest tests/test_runtime_prompt.py tests/test_prompt_service.py -v` and expect PASS.
- [ ] Commit `feat: runtime prompt layering with digit read-back rule`.

### Task 7: Handoff tool, guarded tools, tool-call limits

**Files:**
- Modify: `src/vap/core/config.py`
- Create: `src/vap/runtime/__init__.py`, `src/vap/runtime/handoff.py`, `src/vap/runtime/tools.py`, `tests/test_handoff_tools.py`

**Interfaces:**
- Consumes: Task 4 D-LLM-3/4/5; Task 5 `ToolCall`.
- Produces: `Settings.max_tool_calls_per_turn: int = 5`, `max_tool_calls_per_conversation: int = 20`, `max_model_calls_per_turn: int = 4`, `max_handoffs_per_conversation: int = 6`, `tool_loop_repeat_limit: int = 2`.
- `allowed_targets(agent: Agent, roster: Sequence[Agent]) -> dict[str, Agent]`: an orchestrator maps active department slugs to agents; a department maps `{"orchestrator": <orchestrator>}`.
- `make_transfer_tool(targets: Sequence[str]) -> BaseTool`: name `transfer_to`, args `target: Literal[*targets]`, `issue_summary: str` (1–600 chars), `announcement: str` (1–300 chars), `return_direct=True`, returns `"transferring"`. Invalid-target handling follows D-LLM-4; the fallback is to validate inside the tool and return an error string while still letting the loop continue.
- `tools_for_turn(agent, roster, *, handoff_allowed: bool, extra: Sequence[BaseTool]) -> list[BaseTool]`. `transfer_to` is **omitted** when `handoff_allowed` is false. It is false for the incoming agent in the same turn, and false once `Conversation.handoff_count >= max_handoffs_per_conversation`.
- `@dataclass ToolCtx(conversation_id, run_id, agent_id, session_factory, conversation_calls_used: int)`; `guard_tool(tool: BaseTool, ctx: ToolCtx, *, side_effecting: bool) -> BaseTool`. The key is `sha256(conversation_id, run_id if read_only else "conv", name, canonical_json(args), args.get("request_id"))`. An identical key returns the stored result (`cached_hit=True`). The same name and args more than `tool_loop_repeat_limit` times in a turn is refused with an explanatory result. Every call writes a `ToolCall` row. Over the per-conversation cap, the tool returns "Tool limit reached; answer without tools."
- `limit_middleware(settings: Settings) -> list[AgentMiddleware]`: `ToolCallLimitMiddleware(run_limit=max_tool_calls_per_turn, exit_behavior="continue")` and `ModelCallLimitMiddleware(run_limit=max_model_calls_per_turn, ...)`, configured per D-LLM-5.

- [ ] Tests (RED), with a fake tool counting executions: `test_orchestrator_targets_are_active_departments`, `test_department_can_only_target_orchestrator`, `test_no_transfer_tool_when_disabled`, `test_transfer_tool_is_return_direct_with_literal_targets`, `test_invalid_target_does_not_crash` (per D-LLM-4), `test_identical_read_only_call_in_turn_executes_once`, `test_side_effecting_call_not_repeated_next_turn`, `test_new_request_id_allows_repeat`, `test_loop_guard_refuses_third_identical_call`, `test_conversation_tool_cap_returns_message_not_exception`, `test_limit_middleware_uses_settings`.
- [ ] Implement. Run `uv run pytest tests/test_handoff_tools.py -v` and expect PASS.
- [ ] Commit `feat: transfer_to handoff tool, idempotent tool guard, call limits`.

### Task 8: LLM turn streaming (reasoning split, usage, handoff detection)

**Files:**
- Create: `src/vap/runtime/llm_turn.py`, `tests/fakes/__init__.py`, `tests/fakes/chat.py`, `tests/test_llm_turn.py`, `scripts/live/check_llm.py`

**Interfaces:**
- Consumes: D-LLM-1/2/3/6/7; Task 7 tools and middleware; Task 6 prompt parts.
- Produces: `make_chat_model(agent: Agent, api_key: SecretStr) -> BaseChatModel` (`ChatSarvam(model_name=agent.model_name, streaming=True, sarvam_api_key=..., **agent.model_params)`; never `stream_options`). `build_agent(model: BaseChatModel, tools: list[BaseTool], settings: Settings) -> CompiledAgent` (no `system_prompt` arg; the system prompt is passed as a `SystemMessage` in the input; cache per D-LLM-6 on `(agent.id, agent.version, roster_hash)` only if it is slow). Events: `ContentDelta(text: str)`, `HandoffRequested(target: str, issue_summary: str, announcement: str)`, `LlmDone(units: Units, ttft_ms: int | None, total_ms: int, estimated: bool, empty_due_to_length: bool)`, `LlmEvent = ContentDelta | HandoffRequested | LlmDone`. `stream_llm_turn(graph: CompiledAgent, messages: list[BaseMessage], clock: Callable[[], float] = time.monotonic) -> AsyncIterator[LlmEvent]`. It strips leading whitespace from the first content. Reasoning is counted only (`reasoning_content` chars and tokens never yielded). Usage comes from the trailing chunk; if that is missing, `estimated=True` with tokens from `count_tokens`. `LlmDone` is always the last event. `partial_units(content_so_far: str, prompt_tokens_est: int) -> Units` is used when the stream is cancelled.
- `tests/fakes/chat.py`: `ScriptedChat(BaseChatModel)` yields scripted `AIMessageChunk`s (content, reasoning in `additional_kwargs`, tool calls, a trailing usage chunk) and records how many calls it receives. It is reused by Tasks 11, 12, 13 and 18.

- [ ] Tests (RED): `test_reasoning_never_in_content_deltas`, `test_leading_newline_stripped`, `test_usage_from_trailing_chunk`, `test_usage_estimated_when_missing`, `test_reasoning_tokens_estimated_from_output_minus_content` (when D-LLM-2 says details are absent), `test_transfer_emits_handoff_and_no_second_model_call`, `test_ttft_measured_to_first_content_not_reasoning`, `test_empty_content_with_length_flagged`, `test_chat_model_kwargs_never_include_stream_options`.
- [ ] Implement. Run `uv run pytest tests/test_llm_turn.py -v` and expect PASS.
- [ ] Write `scripts/live/check_llm.py` (one real turn on `DEFAULT_MODEL` through `build_agent` + `stream_llm_turn`, plus one forced `transfer_to`; cap 3 calls). It asserts content deltas are non-empty, usage is present, and the handoff args are complete. Run it with `VAP_LIVE=1` and it should PASS.
- [ ] Commit `feat: streaming llm turn with reasoning split and usage capture`.

### Task 9: Provider protocols, Sarvam STT/TTS adapters, stubs, sentence chunker

**Files:**
- Modify: `src/vap/core/config.py`
- Create: `src/vap/voice/protocols.py`, `src/vap/voice/sarvam_stt.py`, `src/vap/voice/sarvam_tts.py`, `src/vap/voice/stubs.py`, `src/vap/voice/chunker.py`, `tests/test_chunker.py`, `tests/test_sarvam_adapters.py`, `scripts/live/check_stt.py`, `scripts/live/check_tts.py`

**Interfaces:**
- Consumes: D-STT-1..6, D-TTS-1..6.
- Produces: `Settings.voice_providers: Literal["sarvam","stub"] = "sarvam"`, `tts_sample_rate: int` (per D-TTS-1), `stt_stream_type: Literal["fast","balanced"]` (per D-STT-6).
- STT: `@dataclass(frozen=True) SttConfig(language_code: str, sample_rate: Literal[8000, 16000] = 16000, stream_type: str = "fast", keyterms: tuple[str, ...] = ())`. Events `SttPartial(utterance_id: int, text: str)`, `SttFinal(utterance_id: int, text: str, language: str | None)`, `SttClosed(billed_audio_s: float | None, error: str | None)`. `class SttSession(Protocol)`: `async begin_utterance() -> None`, `async send_audio(pcm: bytes) -> None`, `async end_utterance() -> None`, `events() -> AsyncIterator[SttEvent]`, `async close() -> None`, `closed: bool`. `SttFactory = Callable[[SttConfig], Awaitable[SttSession]]`.
- TTS: `@dataclass(frozen=True) TtsConfig(model: str, speaker: str, language_code: str, sample_rate: int, pace: float | None = None, pitch: float | None = None, loudness: float | None = None)`; `tts_config_for(agent: Agent, language: str, sample_rate: int) -> TtsConfig`. Events `TtsAudio(pcm: bytes)`, `TtsSegmentDone()`. `class TtsSession(Protocol)`: `async speak(text: str) -> None` (convert + flush; raises `ValueError` if `len(text) >= 500`), `async reconfigure(cfg: TtsConfig) -> None` (per D-TTS-3), `audio() -> AsyncIterator[TtsEvent]`, `async close() -> None`. `TtsFactory = Callable[[TtsConfig], Awaitable[TtsSession]]`.
- Sarvam: `sarvam_stt_factory(api_key: SecretStr) -> SttFactory` (realtime WS, `model="saaras:v4"`, endpointing per D-STT-2, base64 PCM), `sarvam_tts_factory(api_key: SecretStr) -> TtsFactory` (`model` from config, `send_completion_event=True`, codec per D-TTS-1). Each adapter takes an optional injected socket for tests. Provider errors are logged by class name only.
- Stubs: `StubStt` (final = `"stub transcript"` on `end_utterance`, partials on audio), `StubTts` (returns `len(text) × 10 ms` of zero PCM, then `TtsSegmentDone`, and records `spoken: list[tuple[speaker, text]]`). `providers_for(settings) -> tuple[SttFactory, TtsFactory, ChatModelFactory]`, where `ChatModelFactory = Callable[[Agent], BaseChatModel]`. In stub mode the chat model is a small echo model in `stubs.py`.
- Chunker: `class SentenceChunker(max_chars: int = 480)` with `push(delta: str) -> list[str]` and `flush() -> list[str]`. It splits after `. ! ? । ॥` followed by whitespace and on newlines, never inside a decimal like `4.5` or `Rs. 20`, hard-splits at the last space before `max_chars`, and never emits empty or whitespace-only text.

- [ ] Tests (RED): `test_splits_on_sentence_end`, `test_hindi_danda_splits`, `test_decimal_not_split`, `test_over_480_chars_hard_split_on_space`, `test_flush_returns_remainder`, `test_never_emits_blank`, `test_stt_adapter_maps_partial_and_final` (fake socket yields SDK-shaped messages), `test_stt_adapter_sends_base64_pcm_and_manual_markers`, `test_stt_adapter_session_end_reports_billed_seconds`, `test_tts_adapter_configures_codec_rate_and_speaker`, `test_tts_adapter_rejects_500_chars`, `test_tts_adapter_decodes_audio_and_completion_event`, `test_stub_providers_selected_by_setting`.
- [ ] Implement. Run `uv run pytest tests/test_chunker.py tests/test_sarvam_adapters.py -v` and expect PASS.
- [ ] Write the live checks. `check_stt.py` sends the fixture through `sarvam_stt_factory` and asserts the final contains "account" and at least one partial arrived (cap 15 s). `check_tts.py` sends 2 sentences, asserts PCM bytes > 0 and a `TtsSegmentDone` per sentence, and prints TTFB ms (cap 200 chars). Run both with `VAP_LIVE=1` and they should PASS.
- [ ] Commit `feat: provider protocols, sarvam stt/tts adapters, stubs, sentence chunker`.

### Task 10: Audio-in relay (VAD gate → STT, connection strategy, reconnect)

**Files:**
- Create: `src/vap/voice/audio_in.py`, `tests/test_audio_in.py`, `scripts/live/check_audio_in.py`

**Interfaces:**
- Consumes: Task 3 `VadGate`; Task 9 `SttFactory`, `SttConfig`; D-STT-2/3.
- Produces events: `SpeechBegan(at_ms: int)`, `SpeechFinished(at_ms: int, last_voice_ms: int)`, `Partial(utterance_id: int, text: str)`, `Final(utterance_id: int, text: str, language: str | None, eos_to_final_ms: int)`, `SttFailed(reason: str)`; `InEvent` is their union. `class AudioIn(vad: VadGate, stt_factory: SttFactory, cfg: SttConfig, clock: Callable[[], float] = time.monotonic)` with `async push(pcm: bytes) -> None`, `events() -> AsyncIterator[InEvent]`, `forwarded_ms: int` (audio actually sent to Sarvam, the STT billing unit), `in_speech: bool`, `speech_ms: int`, `async close() -> float | None` (billed seconds reported by Sarvam, if any).
- Strategy per D-STT-3: connect lazily on `SpeechStarted`, buffer frames in order while connecting, keep the connection warm, reconnect transparently once it is closed. On a disconnect mid-utterance, reconnect once and resend the current utterance's buffered audio (both sends count in `forwarded_ms`). A second failure yields `SttFailed`. An empty final is dropped. The utterance buffer is cleared once its final arrives.

- [ ] Tests (RED), with `StubStt` variants and a fake `prob`: `test_no_audio_forwarded_during_silence`, `test_preroll_sent_first_after_connect`, `test_frames_buffered_while_connecting_keep_order`, `test_endpointing_markers_follow_vad` (per D-STT-2), `test_forwarded_ms_counts_only_gated_audio`, `test_disconnect_mid_utterance_reconnects_and_resends`, `test_second_failure_emits_stt_failed`, `test_empty_final_dropped`, `test_utterance_buffer_released_after_final`, `test_eos_to_final_ms_measured`, `test_sample_rate_is_parameter` (an 8000 config reaches the factory).
- [ ] Implement. Run `uv run pytest tests/test_audio_in.py -v` and expect PASS.
- [ ] Write `check_audio_in.py`: the fixture plus 2 s of silence, real Silero, real STT, paced in real time. It asserts one `Final` containing "account" and `forwarded_ms` below the total audio ms (cap 15 s). Run it with `VAP_LIVE=1`; it should PASS. Record whether `close()` billed seconds ≈ `forwarded_ms`, which confirms or updates D-STT-4.
- [ ] Commit `feat: vad-gated stt relay with reconnect`.

### Task 11: Turn pipeline (events, persistence, handoff, usage, latency, tracing)

**Files:**
- Create: `src/vap/runtime/events.py`, `src/vap/runtime/pipeline.py`, `src/vap/runtime/turn_store.py`, `src/vap/runtime/tracing.py`, `tests/test_pipeline.py`, `tests/test_pipeline_handoff.py`, `scripts/live/check_turn.py`

**Interfaces:**
- Consumes: Tasks 5–9.
- Produces `events.py` (all `StrictModel`, with `type` as a `Literal` discriminator): `Ready(conversation_id: UUID, output_sample_rate: int, max_call_s: int)`; `SpeechStart`; `SpeechEnd`; `TranscriptPartial(utterance_id: int, text: str)`; `TranscriptFinal(utterance_id: int, text: str, language: str | None)`; `AgentTextDelta(turn_id: UUID, agent_id: UUID, text: str)`; `AgentRef(id: UUID, name: str)`; `HandoffEv(type="handoff", turn_id, from_agent: AgentRef, to_agent: AgentRef, announcement: str)`; `AudioStart(turn_id, agent_id)`; `AudioStop(turn_id, reason: Literal["done","barge_in"])`; `UsageItem(stage, model_id, units: dict[str, int], cost_inr: Decimal | None, estimated: bool)`; `TurnLatency(eos_ms, stt_ms, llm_ttft_ms, tts_ttfb_ms, gap_ms: int | None)`; `TurnDone(turn_id, usage: list[UsageItem], cost_inr: Decimal | None, latency: TurnLatency, interrupted: bool)`; `AuthExpiring(expires_in_s: int)`; `ErrorEv(type="error", code: Literal["unsupported","bad_message","stt_unavailable","llm_failed","tts_failed","limit_reached","internal"], message: str)`; `CallEnded(reason: Literal["client_end","max_duration","idle","auth_expired","server_error"])`. `ServerEvent` is the union. Binary audio is yielded as `bytes`.
- Produces `@dataclass CallState(conversation_id, user_id, app: App, active_agent_id: UUID, caller: CallerContext, handoff_count: int)`; `@dataclass TurnInput(text: str | None, kind: TurnKind, utterance_id: int | None, speech_end_at: float | None, eos_ms: int | None, stt_ms: int | None, stt_audio_ms: int)`. A `None` text means the greeting, which uses `GREETING_CUE`. `@dataclass TurnDeps(session_factory, settings, chat_factory: ChatModelFactory, tts_factory: TtsFactory, tracer: CallTracer, clock)`. `run_turn(deps: TurnDeps, state: CallState, inp: TurnInput) -> AsyncIterator[ServerEvent | bytes]`. The order is: `AudioStart` → interleaved `AgentTextDelta` / audio bytes (a TTS consumer task fed by `SentenceChunker`, merged through a queue) → `[HandoffEv` → audio of the announcement in the **outgoing** speaker → incoming agent run with `HandoffBriefing` and no `transfer_to` (reconfigure the TTS per D-TTS-3) → its deltas/audio`]` → `AudioStop(done)` → `TurnDone`. It mutates `state.active_agent_id` and `state.handoff_count` on handoff.
- `turn_store.py`: `async open_turn(session, state, inp) -> AgentRun` (persists the caller `Message` and the turn row); `async close_turn(session, settings, turn, result: TurnResult) -> list[UsageEvent]` (assistant messages with `spoken_text`, `interrupted`, token counts; `HandoffEvent`; UsageEvents for STT (`stt_audio_ms`, estimated per D-STT-4), LLM (per agent call), TTS (chars **sent**); turn latency columns; `LatencySample(source=live)` rows via `record_sample` for `eos` (`model_id=VAD_MODEL_ID`), `stt` (`STT_MODEL`), `llm` (agent model; `ttft_ms`), `tts` (voice model; TTFB in `ttft_ms`) and `e2e` (agent model; `total_ms = gap_ms`). A greeting writes no `eos`, `stt` or `e2e` samples; it writes ONE `greet` sample (`model_id` = agent model, `total_ms = greet_ms` = `CallState.session_start_at` → first greeting audio byte yielded) and sets `AgentRun.greet_ms`. The gap is `speech_end_at` → the first audio byte yielded. **User amendment (metrics):** `eos_ms` = last frame the VAD classified as speech → the moment the server declares end-of-speech (VAD hangover plus any wait for the STT final; store both parts in `TurnLatency` as `eos_ms` and `stt_ms`, and the `eos` sample is the VAD hangover part), and the FIRST caller turn is identifiable by `AgentRun.index` so the dashboard can show first-input gap separately from later gaps. Add `session_start_at: float` to `CallState`; add `greet_ms` to `TurnLatency`. Tests: `test_greeting_writes_one_greet_sample_and_no_e2e`, `test_first_caller_turn_gap_recorded_with_index`.
- `@dataclass TurnResult(...)` holds what `run_turn` accumulated. `SpokenTracker.spoken_text` = the text of sentences whose **first audio chunk was yielded**.
- `tracing.py`: `class CallTracer(langfuse: Langfuse | None, conversation_id: UUID, caller_name: str | None)` with `turn(turn_id, agent) -> AbstractContextManager[TurnSpan]` (trace per turn, `session_id = str(conversation_id)`), `generation(...)`, `event(name, metadata)`, `redact(text) -> str` (replaces the caller name, case-insensitive, with `"[caller]"`). It is a no-op when `langfuse` is None. The LangChain Langfuse callback is **not** used.
- Failure policy: an LLM or TTS exception gives `ErrorEv(llm_failed|tts_failed)`, then a canned apology from `APOLOGY_TEXT` in `constants.py` if the TTS is alive, then `TurnDone`. An empty answer with `empty_due_to_length` speaks `FALLBACK_TEXT`. After a handoff, if the incoming agent's first message has no `?`, set `HandoffEvent.confirmed=False` and log `handoff.unconfirmed`.

- [ ] Tests (RED), using SQLite, `ScriptedChat`, `StubTts` and a fake tracer recording payloads. `test_pipeline.py`: `test_text_seam_turn_event_order`, `test_reasoning_not_sent_to_tts`, `test_tts_receives_sentences_under_500_chars`, `test_turn_done_cost_equals_sum_of_usage_events`, `test_stt_usage_uses_forwarded_audio_ms_and_is_estimated`, `test_latency_samples_written_for_caller_turn` (stages eos/stt/llm/tts/e2e, `source=live`, the e2e `model_id` is the agent model), `test_greeting_writes_no_eos_or_e2e`, `test_greeting_cue_not_stored_as_user_message`, `test_llm_error_speaks_apology_and_emits_error`, `test_length_truncated_empty_answer_speaks_fallback`, `test_langfuse_payload_has_no_caller_name`, `test_logs_have_no_transcript_text` (structlog capture). `test_pipeline_handoff.py`: `test_handoff_announcement_in_outgoing_speaker_then_incoming_speaker`, `test_handoff_persisted_and_active_agent_switched`, `test_incoming_agent_has_no_transfer_tool_same_turn`, `test_handoff_cap_per_conversation_removes_transfer_tool`, `test_incoming_briefing_contains_issue_summary`, `test_missing_confirmation_marks_unconfirmed`, `test_handoff_turn_records_two_llm_usage_rows`.
- [ ] Implement, keeping each file under 500 lines (that is why `turn_store.py` is split out). Run `uv run pytest tests/test_pipeline.py tests/test_pipeline_handoff.py -v` and expect PASS.
- [ ] Write `check_turn.py`: one text-seam turn with a real LLM and TTS on a seeded demo app in a scratch DB (the configured Postgres), cap 2 LLM calls and 400 chars. It asserts audio bytes > 0, `TurnDone.cost_inr` is not None, and `llm` and `tts` UsageEvents exist. Run it with `VAP_LIVE=1` and it should PASS.
- [ ] Commit `feat: transport-agnostic turn pipeline with handoff, ledger, latency, tracing`.

### Task 12: CallSession (greeting, audio → turns, barge-in, limits)

**Files:**
- Modify: `src/vap/core/config.py`
- Create: `src/vap/runtime/call_session.py`, `tests/test_call_session.py`

**Interfaces:**
- Consumes: Task 10 `AudioIn`, Task 11 `run_turn`, events.
- Produces: `Settings.voice_max_call_s: int = 900`, `voice_idle_timeout_s: int = 60` (no caller speech), `barge_in_min_speech_ms: int = 300`. `Send = Callable[[ServerEvent | bytes], Awaitable[None]]`. `class CallSession(deps: TurnDeps, state: CallState, audio_in: AudioIn, send: Send)` with `async start() -> None` (sends `Ready` and runs the greeting turn), `async on_audio(pcm: bytes) -> None`, `async end(reason: str) -> None` (cancels the turn, closes STT/TTS, sets `Conversation.ended_at/ended_reason/duration_ms`, sends `CallEnded`; idempotent), `async wait_closed() -> str` (returns the end reason).
- Rules: one turn task at a time. The turn task forwards `run_turn` output to `send`. `playing_until` = first audio send time + the audio duration sent (sample rate known), so "agent speaking" lasts until playback should be over on the client. **Barge-in** fires when `audio_in.speech_ms >= barge_in_min_speech_ms` while a turn task runs or `now < playing_until`. It cancels the turn task (the pipeline's `finally` persists the truncated `interrupted=True` message and estimated usage under `asyncio.shield`), then sends `AudioStop(barge_in)` and nothing else for that turn. `SttFailed` gives `ErrorEv(stt_unavailable)` and the call continues (the next speech retries the connection). Max duration and idle use `asyncio.timeout`-based watchdogs that call `end("max_duration"|"idle")`.

- [ ] Tests (RED), with a fake clock, stub providers and scripted VAD probabilities: `test_start_sends_ready_then_greeting_audio`, `test_final_transcript_starts_turn`, `test_barge_in_cancels_turn_and_sends_audio_stop`, `test_no_audio_yielded_after_cancel`, `test_barge_in_persists_truncated_interrupted_message` (spoken text = sentences whose audio started), `test_cancelled_turn_records_llm_usage_once_estimated`, `test_barge_in_during_client_playback_after_turn_finished`, `test_echo_shorter_than_barge_in_min_does_not_interrupt`, `test_stt_failure_emits_error_and_call_continues`, `test_max_duration_ends_call`, `test_idle_timeout_ends_call`, `test_end_is_idempotent_and_records_duration`.
- [ ] Implement. Run `uv run pytest tests/test_call_session.py -v` and expect PASS.
- [ ] Commit `feat: call session with greeting, barge-in and call limits`.

### Task 13: WebSocket endpoint `/api/v1/ws/conversations`

**Files:**
- Modify: `src/vap/api/deps.py`, `src/vap/api/v1/router.py`, `src/vap/main.py`, `src/vap/core/config.py`
- Create: `src/vap/api/v1/ws_conversations.py`, `src/vap/schemas/ws.py`, `src/vap/services/call_service.py`, `tests/ws_driver.py`, `tests/test_ws_conversations.py`

**Interfaces:**
- Consumes: Task 12 `CallSession`; Task 9 `providers_for`; Task 5 repos.
- Produces: `authenticate_access_token(session, settings, token: str) -> User` in `deps.py` (shared by `get_current_user` and the WS; raises `InvalidCredentials`). `Settings.voice_max_concurrent_calls: int = 5`, `voice_auth_timeout_s: int = 5`, `voice_max_frame_bytes: int = 16000`, `auth_expiring_lead_s: int = 60`. `schemas/ws.py`: `AuthMsg(type="auth", token: str, app_id: UUID)`, `AuthRefreshMsg(type="auth.refresh", token: str)`, `EndMsg(type="end")`, `ClientMsg = Annotated[AuthMsg | AuthRefreshMsg | EndMsg, Field(discriminator="type")]`, parsed **only** through `TypeAdapter(ClientMsg).validate_json(text)` (StrictModel's strict mode rejects UUID strings after `json.loads`). `call_service.start_call(session, user: User, app_id: UUID) -> CallState` creates the `Conversation` (user-scoped; orchestrator from `app.orchestrator_agent_id`; caller context from `User.full_name`, `preferred_language or app.default_language`); `AppNotReady` if the app is inactive or has no active orchestrator. `app.state.active_calls: int`, a process-local counter (`# shortcut: per-process count; move to Postgres/Redis when running more than one worker`).
- Protocol: accept → wait ≤ `voice_auth_timeout_s` for `AuthMsg` → `start_call` → `CallSession.start()`. Binary frame → `on_audio`. `AuthRefreshMsg` must decode to the **same** `sub`, then the expiry is extended. Send `AuthExpiring` `auth_expiring_lead_s` before `exp`, and close 4401 at `exp` if no refresh arrived. Unknown `type` (including `"text"`) → `ErrorEv(unsupported)`, and the call stays open. Malformed JSON → `ErrorEv(bad_message)`. Bind structlog contextvars (`conversation_id`, `user_id`) yourself, because `RequestContextMiddleware` skips websocket scopes.
- Close codes: 1000 normal end; 4400 first message not `auth`; 4401 bad or expired token; 4403 app not ready or inactive; 4408 auth timeout; 4413 frame over `voice_max_frame_bytes`; 4429 too many concurrent calls; 4000 max duration; 4001 idle; 1011 internal error.

- [ ] Step 1, decide the WS test driver. `httpx.ASGITransport` does not support websockets, and Starlette's sync `TestClient` runs its own event loop, which would conflict with the aiosqlite fixture. Write `tests/ws_driver.py`, a small in-loop ASGI websocket driver (`connect(app, path) -> WsConn` with `send_json`, `send_bytes`, `receive() -> dict | bytes`, `close_code`, about 60 lines, no new dependency). Prove it with `test_driver_handshake_and_close`. If that proves impractical, use `httpx-ws` as a dev dependency and say so in the commit.
- [ ] Tests (RED), with `voice_providers="stub"` and `ScriptedChat`: `test_auth_first_message_gets_ready_with_conversation_id`, `test_token_in_query_string_is_ignored` (auth still required; the close is 4408), `test_bad_token_closes_4401`, `test_non_auth_first_message_closes_4400`, `test_auth_timeout_closes_4408`, `test_app_not_ready_closes_4403`, `test_conversation_belongs_to_authenticated_user`, `test_text_message_type_gets_unsupported_error`, `test_malformed_json_gets_bad_message`, `test_oversize_frame_closes_4413`, `test_concurrent_call_limit_closes_4429`, `test_auth_expiring_sent_before_exp`, `test_expired_token_without_refresh_closes_4401`, `test_refresh_with_other_users_token_rejected`, `test_refresh_extends_call`, `test_end_message_closes_1000_and_stamps_conversation`, `test_counter_released_on_any_close`, `test_greeting_audio_before_any_caller_audio`.
- [ ] Implement. Mount it under `api_router`. Wire `providers_for(settings)` in the lifespan onto `app.state` so tests can swap it. Run `uv run pytest tests/test_ws_conversations.py -v` and the full `uv run pytest` and expect PASS.
- [ ] Commit `feat: voice websocket endpoint with first-message auth and limits`.

### Task 14: Conversation read APIs (user-scoped and admin)

**Files:**
- Create: `src/vap/schemas/conversation.py`, `src/vap/services/conversation_service.py`, `src/vap/api/v1/conversations.py`, `src/vap/api/v1/admin_conversations.py`, `tests/test_conversations_api.py`
- Modify: `src/vap/api/v1/router.py`, `src/vap/api/v1/admin.py`, `tests/test_admin_authz.py`

**Interfaces:**
- Consumes: Task 5 repo `list_conversations`, `get_for_user`, `get_any`, `turn_bundle`, `sum_cost`.
- Produces: `ConversationSummary{id, app_id, app_name, user_id, started_at, ended_at, ended_reason, duration_ms, turns, handoff_count, cost_inr: Decimal | None, price_known: bool}`; `ConversationDetail{summary, messages: [MessageRead{id, run_id, role, agent_id, agent_name, text, interrupted, input_tokens, output_tokens, reasoning_tokens, created_at}], turns: [TurnRead{id, index, kind, interrupted, latency: TurnLatency, usage: list[UsageItem], cost_inr}], handoffs: [HandoffRead{run_id, from_agent, to_agent, issue_summary, announcement, confirmed}], tool_calls: [ToolCallRead]}`. Routes: `GET /api/v1/conversations` and `GET /api/v1/conversations/{id}` (the current user's only; another user's id → 404). `GET /api/v1/admin/conversations?app_id=&user_id=&limit=50&offset=0` and `GET /api/v1/admin/conversations/{id}` (all users).

- [ ] Tests (RED): `test_user_lists_only_own_conversations`, `test_user_gets_404_for_others_conversation`, `test_admin_lists_across_users_and_filters_by_app`, `test_detail_includes_turn_latency_usage_and_handoffs`, `test_detail_cost_none_when_any_stage_unpriced`, `test_limit_bounds_422` (limit 1–200), plus the new admin routes added to the `test_admin_authz.py` parametrization.
- [ ] Implement. Run `uv run pytest tests/test_conversations_api.py tests/test_admin_authz.py -v` and expect PASS.
- [ ] Commit `feat: conversation history api, user-scoped and admin`.

### Task 15: Web audio and call client library

**Files:**
- Modify: `web/vite.config.ts` (`/api` proxy gets `ws: true`), `web/src/api/baseApi.ts` (export `refreshAccessToken(): Promise<string | null>` reusing the single-flight refresh)
- Create: `web/src/features/talk/audio/capture-worklet.ts`, `web/src/features/talk/audio/resample.ts`, `web/src/features/talk/audio/capture.ts`, `web/src/features/talk/audio/player.ts`, `web/src/features/talk/callSocket.ts`, `web/src/features/talk/callEvents.ts`, `web/src/features/talk/transcriptReducer.ts`, `web/src/test/fakeAudio.ts`, `web/src/test/fakeWebSocket.ts`, tests beside each file (`*.test.ts`)

**Interfaces:**
- Produces: `callEvents.ts` holds TS types mirroring Task 11 `ServerEvent` exactly (Decimal arrives as a string). `downsampleTo16k(input: Float32Array, inRate: number): Int16Array` (averaging decimator, clamps to int16). `startCapture(onFrame: (pcm: ArrayBuffer) => void): Promise<{ stop(): void; ctx: AudioContext }>` (`getUserMedia({audio:{echoCancellation:true, noiseSuppression:true, autoGainControl:true, channelCount:1}})`; the worklet is loaded with `audioWorklet.addModule(new URL("./capture-worklet.ts", import.meta.url))`, and if the Vite build cannot emit it, move a plain-JS worklet to `web/public/`; frames are ~32 ms). `class PcmPlayer(ctx: AudioContext, sampleRate: number)` with `enqueue(pcm: ArrayBuffer): void` (gapless scheduling), `stop(): void` (stops every scheduled source now), `get playing(): boolean`. `class CallSocket({ url, appId, getToken, refresh, onEvent, onAudio, onClose })` with `connect()`, which sends `{type:"auth", token, app_id}` as the first message and never puts the token in the URL; `sendAudio(pcm)`; `end()`. It answers `auth.expiring` with `{type:"auth.refresh", token: await refresh()}`. It drops binary frames between `audio.stop` and the next `audio.start`. `transcriptReducer(state: TranscriptState, ev: ServerEvent): TranscriptState`: a partial **replaces** the current partial, a final appends a caller line and clears the partial, deltas concatenate into one agent bubble per `(turn_id, agent_id)`, a handoff inserts a banner `{from, to, announcement}`, `turn.done` attaches `{cost_inr, latency, usage}` to the turn, `audio.stop(barge_in)` marks the bubble interrupted.

- [ ] Tests (RED, vitest): `downsample 48k to 16k has a third of the samples and preserves a DC level`, `downsample clamps to int16`, `player schedules chunks back to back`, `player.stop stops all scheduled sources`, `CallSocket sends auth first and the URL has no token`, `CallSocket answers auth.expiring with auth.refresh`, `audio after audio.stop for the same turn is dropped`, `partial replaces previous partial`, `final appends and clears partial`, `agent deltas concatenate per turn and agent`, `handoff inserts banner with from, to and announcement`, `turn.done attaches cost and latency`.
- [ ] Implement. Run `cd web && npm test -- --run && npm run lint && npm run build` and expect PASS.
- [ ] Commit `feat(web): audio capture, pcm player, call socket, transcript reducer`.

### Task 16: Web "Talk to this app" page

**Files:**
- Modify: `web/src/app/routes.tsx` (`/talk`, `/talk/:appId`, lazy), `web/src/app/Layout.tsx` (nav "Talk")
- Create: `web/src/features/talk/TalkPage.tsx`, `web/src/features/talk/AppPicker.tsx`, `web/src/features/talk/TranscriptPane.tsx`, `web/src/features/talk/TurnChips.tsx`, `web/src/features/talk/CallControls.tsx`, `web/src/features/talk/useCall.ts`, `web/src/features/talk/TalkPage.test.tsx`

**Interfaces:**
- Consumes: Task 15 library; existing `appsApi` (`ready` apps only).
- Produces: a page with an app picker (ready apps only; a not-ready app is not selectable and shows "needs an orchestrator"); an Alert "Use headphones: speakers let the agent hear itself and interrupt"; Start call (requests the mic, then opens the socket; a mic denial shows "Microphone access is blocked" and opens no socket); a live transcript (an italic grey partial replaced in place, finals appended, streaming agent bubbles labelled with the agent name, a handoff banner "from → to" plus the announcement, an "interrupted" tag); per-turn chips (`₹ computed`, `gap ms`, `LLM TTFT ms`, tokens in/out/reasoning; "price unknown" when null); a call timer `mm:ss` against `max_call_s`; End call. Close codes map to messages: 4401 "Session expired, sign in again", 4403 "App not ready", 4429 "Too many calls in progress", 4000 "Maximum call length reached". `useCall` owns `CallSocket`, `PcmPlayer`, capture and the reducer, and calls `player.stop()` on `audio.stop`.

- **User amendment — newbie-friendly (binding):** the user is not a DevOps person. The page must work with zero setup knowledge: (1) the sidebar has "Talk to an agent" and "Conversations" entries (plus a primary button on the Apps list and on a ready app's detail page: "Talk to this app"); (2) a plain 3-step strip at the top: "1 Pick an app → 2 Allow the microphone → 3 Press Start and speak"; (3) a status line in plain words that is always visible (`Connecting…`, `Listening — speak now`, `Agent is thinking…`, `Agent is speaking — talk to interrupt`, `Call ended`), never raw event names; (4) each turn chip has a tooltip in everyday language, e.g. "Response gap: how long you waited after you stopped talking until the agent started speaking. Under 1 second feels natural."; (5) errors are actionable sentences ("Microphone blocked — click the lock icon in the address bar and allow the microphone, then press Start again"), never codes; (6) a collapsible "What do these numbers mean?" panel; (7) the first-run empty state, if no app is ready, links to the Demo Bank app or to creating an orchestrator. Tests: `plain status line transitions`, `first run empty state links to apps`, `chip tooltips explain response gap`.

- [ ] Tests (RED, fake WebSocket, fake AudioContext, stubbed `getUserMedia`): `only ready apps are selectable`, `start requests mic then opens socket`, `mic denied shows message and opens no socket`, `headphones advice shown`, `partial then final renders one caller line`, `handoff banner shows from to and announcement`, `turn chips show computed cost and gap`, `unpriced turn shows price unknown`, `audio.stop calls player.stop`, `end call sends end and stops capture`, `close 4401 shows session expired`, `timer counts up`.
- [ ] Implement. Run all web checks and `bash scripts/check_line_cap.sh`; expect PASS.
- [ ] Commit `feat(web): talk to this app voice page`.

### Task 17: Web conversation history and response-gap breakdown

**Files:**
- Modify: `web/src/api/baseApi.ts` (tag `Conversation`), `web/src/app/routes.tsx`, `web/src/app/Layout.tsx` (nav "Conversations"), `web/src/features/latency/LatencyPage.tsx`
- Create: `web/src/features/conversations/conversationsApi.ts`, `ConversationsPage.tsx`, `ConversationDetailPage.tsx`, `TurnTable.tsx`, `ConversationsPage.test.tsx`, `web/src/features/latency/GapBreakdownCard.tsx`

**Interfaces:**
- Consumes: Task 14 admin routes; the existing `GET /admin/latency?source=live` (`LatencyStats` per stage).
- Produces: a list (app, user id, started, duration, turns, handoffs, ₹ computed or "price unknown"; filter by app; paging); a detail view (the message timeline with agent names, interrupted tags and tokens; handoff rows with the summary and a confirmed flag; a turn table with eos/STT/LLM TTFT/TTS TTFB/gap ms and ₹ per stage). `GapBreakdownCard` on the latency page shows p50/p90 for the live `greet` (labelled "First response after call start"), `eos` ("Time to detect you stopped talking"), `stt`, `llm` (TTFT), `tts` (TTFB) and `e2e` ("Response gap") rows, plus the first-caller-turn gap vs later-turn gap (needs `turn_index` in the live samples endpoint filter or the conversations turn data; choose the smaller change and say which), with the e2e p90 red when `over_budget`. The conversation detail turn table also shows `greet_ms`, `eos_ms`, `stt_ms`, LLM TTFT, TTS TTFB and gap per turn. It is rendered only when live rows exist. This is the "only if small" decomposition, and it needs no new backend route.

- **User amendment — newbie-friendly (binding):** a "How is my agent doing?" summary at the TOP of the Latency page and conversation list, in plain words with a traffic-light verdict per metric (green/amber/red PLUS text, never colour alone): "First hello after the call starts: 1.2 s — OK", "Time to notice you stopped talking: 0.7 s — OK", "Wait after you finish your sentence (90% of the time under): 1.4 s — too slow, target under 1 s", with a one-line "what to try" hint per red item (e.g. lower the silence wait setting, pick a faster model). Every metric name has an info icon with a one-sentence explanation. Include a short "Reading this page" section that explains p50 ("the typical call") and p90 ("9 out of 10 calls are faster than this") in everyday terms. An empty state says "No calls yet — press Talk to an agent and have a short chat; numbers appear here after your first call." Tests: `summary shows plain verdict with text and not colour only`, `empty state links to talk page`, `p90 explained in words`.

- [ ] Tests (RED): `list shows computed cost and price unknown`, `detail shows handoff and interrupted tags`, `turn table shows gap decomposition`, `gap card hidden without live samples`, `gap card marks e2e p90 over budget`.
- [ ] Implement. All web checks pass. Commit `feat(web): conversation history and response-gap breakdown`.

### Task 18: Fake-audio end-to-end, smoke WebSocket step, live-check runner

**Files:**
- Create: `tests/test_voice_e2e.py`, `scripts/live/run_all.py`, `scripts/live/check_ws_call.py`
- Modify: `scripts/smoke.py`, `pyproject.toml` (add `websockets` to dev deps explicitly; it is only a transitive dependency today), `Makefile` (`make live`), `scripts/README.md`

**Interfaces:**
- Consumes: everything above; `tests/ws_driver.py`; fixtures.
- `test_voice_e2e.py`, through the real WS handler with stub STT/TTS, `ScriptedChat`, real `VadGate` with real Silero on the fixture, and SQLite: `test_full_call_greeting_turn_handoff_bargein_end`. It asserts this event sequence: `ready` → greeting `audio.start`, bytes, `turn.done` → fixture frames (paced instantly) → `speech.start`, `transcript.partial`, `speech.end`, `transcript.final` → deltas, audio, `handoff`, incoming deltas, `turn.done` → frames during playback → `audio.stop(barge_in)` → `end` → close 1000. In the DB: 2+ turns, an interrupted assistant message, one `HandoffEvent`, UsageEvents for stt/llm/tts with non-null cost, LatencySamples `source=live` for eos/stt/llm/tts/e2e, `Conversation.ended_reason="client_end"`, and no `audio_ref` column anywhere.
- `smoke.py --ws`: logs in, picks or creates a ready app, opens the WS with `websockets`, sends the fixture as 32 ms PCM frames, and expects `ready`, greeting `turn.done`, `transcript.final`, a caller `turn.done`, then sends `end`. By default it targets a server started with `VOICE_PROVIDERS=stub`. With `SMOKE_LIVE=1` it targets a server with real Sarvam providers (cap: one call ≤ 30 s, reported as "live").
- `run_all.py`: runs every `scripts/live/check_*.py` in order under one shared `SpendGuard` (₹ 15 total cap), prints PASS/FAIL/SKIP per check plus `spent_inr`, and exits non-zero on any FAIL.

- [ ] Write `test_voice_e2e.py` (RED until wiring gaps are fixed), then fix the gaps. Run the full suite with `uv run pytest` and expect PASS.
- [ ] Extend `smoke.py`. Run it against `scripts/dev.sh` with `VOICE_PROVIDERS=stub`; every step should PASS.
- [ ] Run `VAP_LIVE=1 uv run python scripts/live/run_all.py`. Every check should PASS within the cap. Record the spend and any surprises in `docs/superpowers/spikes/decisions.md` (update decisions whose evidence changed). Then run `SMOKE_LIVE=1 uv run python scripts/smoke.py --ws` against a live-provider server.
- [ ] Commit `test: fake-audio e2e, websocket smoke step, live-check runner`.

### Task 19: Manual browser QA checklist (things hermetic tests cannot prove)

**Files:**
- Create: `docs/superpowers/qa/2026-12-06-voice-manual-qa.md`

**Interfaces:** A checklist with a pass/fail column, a tester and a date. Each item has its own steps and expected result. Items:
- Chrome and Firefox mic permission prompt, and the denied path.
- The AudioWorklet loads in a production build (`npm run build && npm run preview`).
- Greeting is heard within 2 s of Start.
- First words are not clipped. Say "four five seven" right after silence and check the transcript.
- Partials update in place.
- Interrupting mid-sentence stops audio within ~300 ms, and the bubble is marked interrupted.
- Laptop speakers without headphones: does the agent interrupt itself? Note `barge_in_min_speech_ms` and echo cancellation behaviour.
- Handoff: the announcement is in the outgoing voice, then the incoming agent asks "As per the info I received … am I correct?" in its own voice, and the banner shows.
- Digit read-back happens before any action.
- Hindi caller (`hi-IN` app) gets Devanagari transcript and Hindi speech.
- Turn chips show ₹ and gap. The conversation detail matches them. The latency page gap card appears.
- A call longer than 15 minutes, or a forced short `ACCESS_TOKEN_TTL_MIN=2`, survives through in-band refresh.
- Unplugging the network mid-call ends the call cleanly and the UI shows a message.
- Two tabs plus a 6th concurrent call give the "too many calls" message.
- The Langfuse UI shows a session per conversation, one trace per turn, a handoff event, and no caller name.

- [ ] Write the checklist. Run it once on the dev stack with `SARVAM_API_KEY` set (a human with a mic; the implementer prepares the stack and records the results). File any failure as an incident through `incident-handler`.
- [ ] Commit `docs: voice manual qa checklist and first run results`.

### Task 20: Docs sync, security review, final verification

**Files:**
- Modify: `IMPLEMENTATION_PLAN.md`, `README.md`, `AGENTS.md` (only if a rule changed), `.env.example` (new `VOICE_*`, `VAD_*` and limit settings), `doc/feature/*.md` + `doc/feature/index.md` (via `doc-sync`)

**Interfaces:** No new code, unless review findings require fixes (each fix gets its own test).

- [ ] Security review checklist, each item verified by grep or a test and recorded in the commit body:
  - The WS token is never in a URL or a log (`grep -rn "token" src/vap/api/v1/ws_conversations.py` shows no log calls with it).
  - Close codes and limits match Task 13.
  - No `print`, and no transcript text or audio bytes in log calls (`grep -rn "log\.\(info\|warning\|error\)" src/vap/runtime src/vap/voice`).
  - `SARVAM_API_KEY` appears only in Settings and the adapter factories.
  - Every conversation read path is user-scoped or admin-gated.
  - The Langfuse payload redaction test exists.
  - No `stream_options` anywhere (`grep -rn stream_options src` is empty).
  - Spend controls: max call duration, concurrent calls, and tool/model/handoff caps.
- [ ] Update `IMPLEMENTATION_PLAN.md`: move voice runtime from Planned to Components/Architecture; record decisions D-* (link the ledger); update Open Decisions (STT billing basis per D-STT-4, cached/reasoning usage per D-LLM-2); revise the plan sequence; add the telephony STT eval harness as next. README: a voice section (quickstart for Talk, headphones note, `make live` with the opt-in warning, status). Delegate the `doc/feature/` concept docs to `doc-sync`; the main thread validates links and the index.
- [ ] Run a `/code-review` pass over the branch diff at a high level and fix confirmed findings with tests.
- [ ] Run `scripts/test.sh`, `uv run python scripts/smoke.py --ws` (stub) and `VAP_LIVE=1 uv run python scripts/live/run_all.py`. All should be green.
- [ ] Commit `docs: voice runtime docs sync, security review, final verification`.
