# Voice Agent Builder — Design

Status: draft for approval. Date: 2026-12-06. Extends the existing base app (auth, Postgres, structlog, Langfuse request tracing). Supersedes the "agent-as-tool / AgentRun tree / AgentLink cycle check" parts of `IMPLEMENTATION_PLAN.md` (see "Plan changes").

Marked **[user]** = decided by the user in conversation. **[call]** = my call, open to correction.

## 1. Intent

EY sells a hosted voice-agent platform to a BPO client. The BPO runs several **apps** (campaigns/programs). Each app has one **orchestrator** agent that greets the caller and hands off to **department agents**. Admins build apps and agents (prompt, tone, language, voice, model). End users talk to an app by voice. The product priority is **monitoring and cost observability**: tokens, latency and ₹ cost per stage, per turn, per conversation, per agent, per app — including what the system instructions themselves cost.

Why now: the client needs per-app cost visibility to bill their own customers, and the team needs to reason about which models and prompts are affordable before going live.

## 2. Goals / non-goals / anti-goals

Goals
- Admin creates apps, creates agents inside an app, picks an orchestrator, edits prompts/tone/voice/model, sees live token estimate and ₹ price for the chosen model while editing.
- User logs in, picks an app, and has a real-time voice conversation; the agent speaks first and already knows who they are.
- Orchestrator → department handoff in the caller's hearing, with the issue carried over so the caller never repeats it.
- Every conversation fully stored in Postgres and fully traced in Langfuse.
- Per-conversation actual cost, and a cost estimator (app + agents called + minutes → ₹).

Non-goals (v1) **[user]**: telephony/IVR/phone numbers; tool & connector integrations (extension point only); agents shared across apps; multi-tenant orgs in one deployment (one deployment = one client); mesh handoff; live reconciliation with Sarvam billing (no usage API exists).

Anti-goals (a failure even if it "works")
- An admin can edit away the handoff-confirmation behaviour or the spoken-style rules.
- Caller PII in logs or Langfuse payloads beyond what the product explicitly decides to store.
- Reasoning text ever reaching TTS or stored history.
- A displayed ₹ number without saying it is computed and which price row produced it.
- Silent cost blow-ups (reasoning models, silence billed as STT, growing history).

## 3. Constraints

- Stack fixed by repo: FastAPI, async everywhere, SQLModel/Alembic, structlog, Langfuse, Postgres :5436, `StrictModel` payloads, layering api → services → repositories → models, 500-line file cap, ruff + pyright + pytest.
- **LangChain only**, no custom LangGraph graphs; Sarvam via `langchain-sarvam` (`ChatSarvam`). **[user]** Voice transport is **WebSocket only**. **[user]**
- Sarvam: auth header `api-subscription-key`; STT `saaras` (realtime WS: only 8000/16000 Hz, `pcm` codecs, base64, 60 s idle timeout); TTS `bulbul:v4-flash` with persona speaker ids, native script, <500 chars/message for low latency, Python `ws.configure()` still takes `target_language_code`. Prices in ₹ ex-GST.
- Secrets (`SARVAM_API_KEY`) only via `.env`/env, never logged.

## 4. Verified facts (spike, 2026-12-06, real API)

- `create_agent(ChatSarvam, tools=[...])` works; tool round trip OK.
- `@tool(return_direct=True)` ends the agent loop right after the tool message (no second LLM call). The model writes a good `issue_summary` argument.
- `usage_metadata` (input/output/total) present on invoke and on aggregated stream.
- `sarvam-105b` puts reasoning in `additional_kwargs["reasoning_content"]`; `content` clean except a leading `"\n"`. It spent **302 output tokens for "Hi there!"** (reasoning billed as output). `sarvam-105b-conversations`: 9 tokens, `reasoning: null`.
- `GET https://api.sarvam.ai/v2/models` works **without auth** and returns per model: `id, display_name, type (chat|decision|embedding), context_length, supports_tools, access (standard|provisioned), beta, reasoning{can_disable,default_on,efforts,default_effort}|null, default_parameters, input_media`. **No pricing.**
- No pricing API, no usage/billing API (dashboard only). STT/TTS responses return no billed units (only `request_id`).

Unverified (builder must check first): raw chat `usage.prompt_tokens_details.cached_tokens` and `completion_tokens_details.reasoning_tokens` (docs say present; LangChain does not surface them); Sarvam's STT realtime billing basis (audio sent vs speech only); `stream_options.include_usage` behaviour through `ChatSarvam`.

## 5. Domain model

Roles: **admin = the existing `User.is_superuser`** (no new role column; `require_superuser` already exists), plus new `User.preferred_language`. **[call]** Because a deployment is one tenant, admin endpoints are role-gated and admins see all apps/agents; end-user data (conversations, messages) stays filtered by `user_id`, admins read everything. AGENTS.md rule 5 (`owner_id` filtering) is amended accordingly — needs sign-off.

- **App**: name, slug, `general_instruction`, `default_language`, `orchestrator_agent_id` (nullable until set), `is_active`.
- **Agent** (belongs to exactly one app **[user]**): `app_id`, name, slug, `description` (used by the orchestrator to route), `instructions`, `tone` (personality text), `languages`, `voice` (`{model: bulbul:v4-flash, speaker, pace…}`), `model_name`, `model_params`, `is_orchestrator`, `source_template_id` (nullable), `version` (bump on edit), `is_active`. Existing `owner_id`, `citation_mode`, `max_delegation_depth`, `model_provider` are dropped or ignored (builder decides migration).
- **PromptTemplate**: reusable instruction/tone text, visible to all admins, usable from any app. **Using one copies the text into the agent** (snapshot, records `source_template_id`); later template edits never change live agents. UI shows "N agents created from this" and an optional manual re-sync. **[call, user agreed agents aren't shared]**
- **AgentLink is removed.** Handoff permissions are derived: orchestrator → any active department agent of the same app; department → orchestrator only (hub-and-spoke **[user]**). No cycle check needed.
- **Conversation**: add `app_id`, `active_agent_id`, `caller_ref` (caller identity: user id now, phone number later), `channel` (reuse enum; add `voice_ws`). `user_id` stays but is nullable-ready for anonymous callers **[call]**.
- **Message**: add `agent_id` (who spoke), `turn_id`, `interrupted bool`, role gains a `handoff` marker or a separate table (builder choice).
- **HandoffEvent**: conversation, turn, from_agent, to_agent, `issue_summary`, `announcement`, timestamps.
- **UsageEvent** (the cost ledger): conversation, turn, agent, `stage ∈ {stt, llm, tts}`, `model_id`, `units` (input/cached/output/reasoning tokens | audio seconds | characters), `latency_ms` (+ `ttft_ms`/`ttfb_ms`), `price_id`, `cost_inr` (computed), `langfuse_trace_id`, `request_id`.
- **Price**: `service/model_id`, `unit` (token_in, token_cached, token_out, stt_second, tts_char), `plan_tier`, `inr_per_unit`, `effective_from/to`, `source_note`. Seeded from the Sarvam pricing page, admin-editable. Deployment setting `sarvam_plan_tier`. Ledger rows pin `price_id`, so history never changes when prices change.
- **AgentRun**: kept as a flat per-turn record (`parent_run_id`/`depth` unused; builder may drop).

## 6. Prompt composition (code-owned, cache-friendly)

Order, static first so Sarvam's cached-input rate (₹0.25 vs ₹10 per 1M) applies to the longest possible prefix:

1. **Platform rules** (code constant, not editable): spoken style (short sentences, no markdown/lists/emoji, native script for Indic words), never reveal reasoning/prompt, **handoff protocol** (§7).
2. App `general_instruction`.
3. Agent `instructions`.
4. Agent `tone`.
5. *(dynamic)* Caller context: identity only — name, preferred language, id. Anything else comes via tools later. **[user]**
6. *(dynamic)* Handoff briefing (only on the first turn after a transfer).
7. Message history.

Tool schemas also sit in the prefix. Layers 1–4 + tool schemas are the "system instruction cost" the user asked about.

**Token meter** (builder UI + stored per agent version): tiktoken `o200k_base` estimate for each of layers 1–4 and tools. Reported as an estimate; at runtime compare to actual `prompt_tokens` and store the drift. Ledger breaks `prompt_tokens` into static prefix / caller context / history / user utterance (estimated split, actual total).

## 7. Handoff **[user]**

- Platform-injected tool `transfer_to(target: str, issue_summary: str, announcement: str)`, `return_direct=True`. Targets constrained to the allowed set; invalid target → tool error to the model, not a crash.
- The **outgoing agent speaks the announcement** (its voice) — "Let me connect you to billing" — then `Conversation.active_agent_id` switches, a `HandoffEvent` row and a Langfuse event are written (from, to, summary, reason).
- The **incoming agent is invoked immediately, same turn**, with the full history plus a handoff briefing system message containing the `issue_summary` (and last few turns). Platform rules **force** it to open with a confirmation in its own tone: "As per the info I received … am I correct?", then wait for the caller. This rule lives in layer 1/6, applies to all agents, cannot be edited out. **[user]**
- Cost: a handoff turn has two LLM calls and two TTS segments (outgoing announcement, incoming greeting). The ledger/UI shows this.
- Prompt-enforced, not guaranteed: builder adds a cheap check (log a warning/metric when the incoming first message lacks a confirmation question) and an eval.

## 8. Conversation runtime

- Stateless server; state in Postgres. **[call]** Each turn: load conversation → active agent (cached compiled `create_agent` keyed `(agent_id, version)`) → run → persist. No long-lived in-memory agent.
- **Greeting**: on conversation start the orchestrator speaks first with caller context; no STT. Greeting latency is the worst-case silence: builder to consider streaming TTS sentence-by-sentence.
- **Turn pipeline** is a transport-agnostic async generator: input (audio frames or text) → events `transcript.partial/final`, `agent.text.delta`, `handoff`, `audio`, `usage`, `turn.done`. The WebSocket handler is an adapter (so telephony/test harness reuse it).
- **Audio path**: browser mic → PCM16 mono 16 kHz binary frames over our WS → Sarvam realtime STT (relay) → on `transcript.final` → LLM streaming → sentence chunker → Sarvam TTS WS (per-agent speaker, `bulbul:v4-flash`, <500 chars/message) → audio frames back.
- **Streaming contract (both directions)**: input shows live: Sarvam realtime STT interim results are relayed as `transcript.partial` (the UI REPLACES the current partial, never appends, since earlier words can be revised) until `transcript.final`. The agent runs on the final transcript by default; starting the LLM on a stable partial is a later experiment judged against the p90 response gap (risk: wasted calls). Output streams: LLM tokens → `agent.text.delta` (reasoning tokens dropped, counted only) → sentence chunker → TTS per sentence → `audio.chunk`, so audio starts after the first sentence. Plan 2's text chat streams `agent.text.delta` first; plan 3 adds audio. The admin test console shows both streams live. **Verified 2026-12-06 (SDK source + docs, no live call)**: Sarvam's realtime STT (`wss://api.sarvam.ai/speech-to-text-realtime/ws`, header `API-SUBSCRIPTION-KEY`, set `model=saaras:v4` explicitly because docs disagree on the default) emits `transcript.partial {utterance_idx, text, language?}` while the caller speaks, then `transcript.final {utterance_idx, text, language, language_confidence, start_s, end_s}`; also `vad.speech_start/speech_end`, `session.begin/end` (`audio_duration_s` = billed audio), `error`, `pong`. Query params: `language_code`, `stream_type` (`fast` = lowest partial latency, `balanced` default, `simulated` = no partials), `mode` (applies to finals only), `keyterms` (v4), `endpointing` (`vad` default | `manual`), `sample_rate` (8000|16000), `threshold`, `silence_duration_ms`, `prefix_padding_ms`, `min_speech_duration_ms`. Client sends `audio_input{audio: base64 PCM}`, `flush`, `ping`, `end`; server closes after 60 s without audio. The legacy `/speech-to-text/ws` endpoint has no partials: do not use it. **Still unverified (live-call check in plan 3)**: whether partials are cumulative or deltas (the UI replaces the partial either way, which is safe), real partial latency, and whether billing counts audio sent or only detected speech. Because `session.end` bills audio duration, our server-side VAD gate stays: it cuts billed seconds if Sarvam bills what we send; Sarvam's own VAD events are a cross-check and barge-in fallback, and its `silence_duration_ms` is the knob for the `eos` hangover when we rely on Sarvam endpointing. **[user requirement]**
- **Barge-in**: user speech start during agent playback cancels in-flight LLM and TTS tasks, tells the client to stop playback, persists the assistant message truncated to what was actually sent with `interrupted=true`. **[call]**
- **Server-side VAD gate (user's idea)**: the browser streams mic audio continuously to *our* server (cheap); our server runs VAD (Silero-class, CPU is enough) and forwards audio to Sarvam STT only during speech. A ring buffer keeps ~300–500 ms pre-roll so word onsets aren't clipped; end-of-speech is declared after a ~500–800 ms hangover (tunable per app). The same VAD gives endpointing and barge-in detection independent of Sarvam, and works unchanged for telephony later. STT cost is counted on seconds actually forwarded. Open design points for the builder: connection strategy (open a Sarvam realtime WS per utterance vs keep one warm; silent keep-alive chunks may be billed, so measure connect latency first; REST STT per utterance, 30 s cap, is the fallback), VAD thresholds, browser echo cancellation / headphones so the agent's own TTS isn't heard as the caller. Optional later: a semantic end-of-turn model (the one place extra compute helps). **[user idea, call on details]**
- **Reasoning**: default model is `sarvam-105b-conversations` **[call]**; picking a reasoning model shows a warning; `reasoning_content` is dropped before TTS/history; leading whitespace stripped.
- Failure behaviour (STT/LLM/TTS error, Sarvam 429/402/503): speak a short canned apology if TTS is alive, emit `error`, record in ledger/Langfuse. Builder decides retry policy.

## 8c. Telephony-grade audio evaluation (co-founder input)

Clean mic recordings are not the target; phone lines are. Before IVR, build an STT evaluation harness (plan 3) that takes known scripts (including account numbers, dates, names), synthesizes or records them, then **degrades them to telephony conditions**: 8 kHz narrowband (G.711 μ-law/A-law round trip), background noise at several SNRs, packet-loss-like clipping. Run through the same pipeline (Sarvam realtime/REST STT at `sample_rate=8000`, `codemix` mode, keyterms on `saaras:v4` for names/brands) and report **WER and digit-sequence accuracy** per condition and language mix (Hinglish, Tamil-English, English). A misheard digit in an account number is worse than a slow reply, so: (a) digit accuracy is a first-class metric with a pass bar set by the team; (b) a platform rule makes every agent **read back digit sequences** and ask for confirmation before acting on them (added to `PLATFORM_RULES` in plan 2, with a test); (c) tool calls that act on an identifier should require a confirmed value. Synthetic degradation is a proxy: a small set of real recorded phone calls (with consent) must back the pass bar before go-live.

## 8b. Reasoning, tool limits and idempotency

**Reasoning never reaches TTS (structural, not filtering).** Sarvam returns reasoning in a separate field (`reasoning_content`; in the spike it never appeared in `content`). The sentence chunker that feeds TTS consumes **only `content` deltas**. Reasoning deltas go to a separate accumulator: dropped from history and TTS, never stored as message content. Tool-call arguments are never spoken either; a handoff `announcement` is spoken from the completed tool argument.
- **Accounted and shown:** reasoning tokens are counted per LLM call and billed at the output rate (spike: 302 output tokens for "Hi there!"). Exact `reasoning_tokens` come from the raw usage object if present (unverified); otherwise `output_tokens − tiktoken(content)` is shown as an *estimate*. The dashboard shows per conversation/turn: reasoning vs answer tokens, ₹ spent on reasoning, and **thinking time** (request start → first content token), which is silence for the caller.
- Reasoning *text* is stored only if an admin enables "keep reasoning" on the agent (default off, since it can contain PII); token counts are always stored. If a reasoning model returns empty content with `finish_reason: "length"`, the runtime speaks a short fallback instead of silence.

**Tool-call limits (framework now, tools later).** Per-agent settings with platform defaults: `max_tool_calls_per_turn` (default 5), `max_tool_calls_per_conversation` (default 20), per-tool timeout, and `max_model_calls_per_turn`. Implemented with LangChain's `ToolCallLimitMiddleware` / `ModelCallLimitMiddleware` (present in langchain 1.5.2). On hitting a limit the model gets a "limit reached, answer without further tools" result, not an exception, and the event is logged and traced. `transfer_to` is exempt but allowed once per turn.

**Idempotency.** A platform wrapper around every tool (agents never call tools directly):
- Key = hash(conversation_id, turn_id, tool name, canonical JSON args). A repeated identical call in the same turn returns the stored result without re-executing.
- Each tool is declared `read_only` or `side_effecting`. Side-effecting tools get a conversation-scoped key, so the same action is not repeated on later turns unless the model passes an explicit new `request_id`. Outbound HTTP tools send the key as an `Idempotency-Key` header, and retries after a timeout reuse it.
- Loop guard: the same tool and args N times in a turn (default 2) → the call is refused with an explanatory result.
- A `ToolCall` table (conversation, turn, agent, tool, args_hash, status, result_ref, duration, cached_hit) feeds the ledger, dashboard and Langfuse tool spans. Tool results never contain secrets (existing rule 6).

## 8a. Library choices (researched and benchmarked 2026-12-06)

| Need | Choice | Why |
|---|---|---|
| VAD | **`pysilero-vad` 3.4.1** (MIT, ONNX; Silero VAD without torch) | Benchmarked here on real Sarvam TTS speech with added noise: P/R 0.94–0.98 from clean down to 0 dB SNR, onsets within ~30–130 ms of truth, **0.06 ms CPU per 32 ms frame** (p99 0.1 ms). Dependency-free wheel. The official `silero-vad` 6.3 pulls in `torch` (GBs) for no gain. Threshold 0.5 gave better recall than 0.7 under noise; 0.7 split utterances. |
| VAD alternative | `ten-vad` 1.0.6.10 | Vendor claims lower latency, but independent comparisons are missing, it is 16 kHz only, and it failed to load here (`libc++.so.1` system library missing): a deployment risk. Skip for v1, revisit only if Silero onset latency hurts. |
| Rejected VAD | `webrtcvad` (original unmaintained since 2017; `webrtcvad-wheels` fork) | Fast but clearly least accurate in noise. |
| End-of-turn (phase 2, optional) | Pipecat **Smart Turn v3** (8 MB ONNX, ~95 ms CPU, 23 languages) | Audio-only, CPU-viable. Check Hindi/Indian-English quality first. LiveKit's turn detector is heavier and tied to `livekit-agents`. Not v1: tune the VAD hangover first. |
| Voice-pipeline frameworks | Pipecat 1.18 / LiveKit Agents 1.9 | Mature and have Sarvam integrations, but we need our own handoff, cost ledger and Langfuse spans, so we build the thin pipeline ourselves and borrow their ideas. Revisit if the custom audio loop proves costly to maintain. |
| Sarvam | `sarvamai` 0.1.50 + `langchain-sarvam` 0.1.2 (spike-verified) | Official SDKs. |
| WebSocket server | FastAPI/Starlette native WebSocket (already a dependency) | No extra library. |
| Tokenizer | `tiktoken` 0.14 (`o200k_base`) | Estimate only; real counts from Sarvam `usage`. |
| Resampling | Client sends 16 kHz PCM16 mono (AudioWorklet). Telephony 8 kHz later: `soxr` (LGPL-2.1, dynamic dependency) or `scipy.signal.resample_poly` | No resampling needed in v1. |

**Tuning insight from the benchmark:** real speech has pauses inside a sentence (~0.3 s here). A hangover shorter than that splits one utterance into two. Start the end-of-speech hangover around 700 ms and make it per-app configurable.

Pin versions in `pyproject.toml` via `uv`; re-check on dependency updates.

## 9. WebSocket protocol (shape; details to builder)

Single endpoint, e.g. `/api/v1/ws/conversations`. First client message `{type:"auth", token, app_id}` (token **not** in URL, to keep it out of logs) → `ready{conversation_id}`. Client: continuous binary audio frames (no client-side VAD required), `end`; the server decides speech start/end and emits `speech.start`/`speech.end` events. Server JSON events: `transcript.partial|final`, `agent.text.delta`, `handoff{from,to}`, `audio.chunk` (binary or base64), `audio.stop`, `turn.done{usage, cost_inr, latency}`, `error{code}`. Access tokens expire in 15 min: define mid-call re-auth/refresh message **[builder]**.

## 10. Observability & cost

- **Langfuse**: `session_id = conversation_id`; one trace per turn with spans `stt`, `llm` (a generation with model, usage incl. cached/reasoning, ₹ cost), `tts`; a `handoff` event; metadata `app_id, agent_id, agent_version, prompt_layer_tokens`. No raw audio, no PII beyond ids (caller name redacted). Existing request-tracing keeps working for REST.
- **Latency per stage**: end-of-speech detection delay (`eos`, i.e. the VAD hangover), STT final latency, LLM TTFT, TTS TTFB, and the **response gap** (`e2e`: caller stops speaking → first audio byte), stored on `UsageEvent`/turn and in `latency_sample`. **p90 is the headline** (also p50/p95), never only the mean: on a phone line a gap over ~1 s reads as a dropped call and callers say "hello?" and talk over the agent. Budget `response_gap_budget_ms = 1000`; the dashboard flags p90 over budget and shows the gap decomposed into eos + STT + LLM TTFT + TTS TTFB so tuning (hangover, model, streaming) is evidence-based. The end-of-speech hangover trades gap against clipping/splitting utterances; tune it against the measured gap, not by feel. **[co-founder input]**
- **Cost computed by us** from measured units × pinned price. UI labels it "computed"; a monthly manual check against the Sarvam dashboard is a documented process, not code. LLM units come from the raw `usage` (cached + reasoning), so a thin wrapper/subclass around `ChatSarvam` or a callback must capture the raw usage object.
- **Admin views (API first)**: cost/tokens/latency per conversation, per turn, per agent, per app, per day; prompt-layer token split; handoff counts; estimated-vs-actual prompt drift.
- **Model catalog**: backend fetches `/v2/models` (TTL cache + manual refresh), filters `type=chat` and `supports_tools`, joins our `Price` rows by model id. Missing price → "price unknown" (never hidden). Shows context length, reasoning options, beta/provisioned flags. Introductory pricing on `sarvam-105b*` ends **2026-12-31**: dated rows handle it.
- **Estimator**: input app + list of agents with minutes (or total minutes + agent mix) → ₹ broken down by stage and agent. Per-agent per-minute profile (turns/min, tokens in/out per turn, TTS chars/min, STT seconds/min, history growth) is **calibrated from the ledger** when data exists, editable defaults otherwise. Output is a range, not a point.

## 11. Approaches considered

| Decision | Options | Chosen |
|---|---|---|
| Transport | POST+SSE push-to-talk; WebSocket duplex | **WebSocket [user]** — needs continuous audio, barge-in, matches telephony later |
| Multi-agent | agent-as-tool (orchestrator stays the voice); handoff | **Handoff [user]** — caller hears each department's own tone |
| Handoff topology | hub-and-spoke; mesh | **Hub-and-spoke [user]** |
| Agent sharing | shared across apps; owned per app | **Owned per app [user]** + copy-on-use templates |
| Agent execution | per-turn `create_agent` from DB state; long-lived per-connection agent; custom LangGraph | **Per-turn `create_agent`** [call] — stateless, restart-safe, rule-compliant |
| Cost source | poll Sarvam dashboard; compute from measured units | **Compute** (no usage API) |
| Prices | scrape docs; own admin-editable table | **Own table** (no pricing API) |

## 12. Plan changes (to apply via doc-sync after approval)

Rewrite `IMPLEMENTATION_PLAN.md` Planned items 1, 3, 5, 6 (agent CRUD, runtime, chat, voice) and Open Decisions; remove AgentLink/cycle-check; add `User.role`, App, PromptTemplate, HandoffEvent, UsageEvent, Price; amend AGENTS.md rule 5; add `SARVAM_API_KEY` (and plan tier) to `.env.example`/Settings. Citations (plan item 4) stay deferred.

## 13. Open for the builder

WebSocket message schema details and token re-auth; module layout under `src/vap/`; Alembic migration of existing agent/conversation tables; tiktoken encoding (`o200k_base` proposed); how to capture raw usage (subclass vs callback); sentence-chunker rules; retry/apology policy; handoff-confirmation check; price seed data and admin CRUD; Sarvam rate limits (60 rpm on pay-as-you-go for `sarvam-105b*` — concurrency ceiling for demo); test strategy with fake STT/LLM/TTS providers behind protocols.

## 14. Calls made after reviewer questions (all **[call]**, change freely)

- **Prices:** seed from the Sarvam pricing page (Appendix A). Reasoning tokens are billed at the output rate (docs: "reasoning tokens bill as output"). `sarvam_plan_tier` is a deployment setting, default `pay_as_you_go`.
- **STT billing basis:** unverified, so the ledger counts seconds actually forwarded to Sarvam and labels STT cost "estimated". After the first real call, compare once against the Sarvam dashboard and adjust.
- **History growth:** sliding window of the last 20 messages plus the latest handoff summary; no summarization in v1. The window size is a per-app setting. The ledger shows history tokens per turn, and the estimator models this window (cost per turn plateaus instead of growing without bound).
- **Caller identity source:** add `full_name` and `preferred_language` (default from app) to `User`; set at registration or by an admin. SSO is out of scope.
- **Concurrency:** demo target is up to 5 simultaneous calls. Runtime handles Sarvam 429/503 with short backoff, and the pay-as-you-go limit (60 rpm for `sarvam-105b*`) is documented as the ceiling.
- **PII / retention:** v1 stores transcripts indefinitely, with no deletion endpoint. Caller name is never sent to Langfuse (placeholder). A retention and deletion policy is a pre-go-live item, not v1.
- **Languages:** English (`en-IN`, `simran_en_customer`) and Hindi (`hi-IN`, `aparna_hi_customer`) are tested live. Other languages are config-driven per agent but untested. Speaker ids are never hardcoded: the speaker list comes from the API's 400 response or the docs, since the roster changes.

## 15. Resolved by the user

1. **Admin web UI is in the first milestone, built together with the backend [user]** (builder form, model/price picker, token meter, dashboards, plus a browser voice test page).
2. AGENTS.md rule 5 amended as in §5 (admins see all; user data filtered by `user_id`). The user asked for AGENTS.md to be updated to match this design, so this was applied; revert if unwanted.
3. Design approved for planning on 2026-12-06; implementation uses cheap (haiku) subagents wherever possible **[user]**.

## Appendix A — price seed (₹, ex-GST, from docs.sarvam.ai pricing page, 2026-12-06)

- Chat per 1M tokens (input / cached input / output): `sarvam-105b` and `sarvam-105b-conversations` 10 / 0.25 / 25 (introductory through 2026-12-31); `glm5.3` 126 / 20 / 390; `gemma4` 35 / 10 / 90. Other models: price unknown until entered.
- STT per minute, billed per second (pay-as-you-go / Pro / Growth / Business): 0.49 / 0.45 / 0.41 / 0.38.
- TTS per 1,000 characters: `bulbul:v3` 3.00 / 2.85 / 2.70 / 2.60; `bulbul:v4-flash` 2.00 / 1.85 / 1.70 / n/a.
