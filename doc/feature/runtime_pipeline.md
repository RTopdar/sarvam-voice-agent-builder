---
type: Module
title: Turn pipeline
description: Transport-agnostic per-turn async generator tying LLM, sentence chunker, TTS, handoff, ledger, latency and tracing together.
resource: src/vap/runtime/pipeline.py
tags: [runtime, pipeline, handoff, ledger, tracing]
status: stable
---

# Turn pipeline

`run_turn(deps, state, inp)` yields `ServerEvent | bytes` (`runtime/events.py`; audio is raw bytes). Order: `AudioStart`, `AgentTextDelta` interleaved with audio, then on handoff `HandoffEv`, the announcement spoken in the **outgoing** voice, the incoming agent's run, then `AudioStop(done)` and `TurnDone`. `TurnInput.text=None` is the greeting: it runs on `GREETING_CUE`, which is never stored as a user message.

- Per agent pass, one LLM task (`stream_llm_turn` into `SentenceChunker` into `tts.speak`) and one TTS task (`tts.audio()`) feed a queue the generator drains. Sentences stay under 500 chars; reasoning never reaches TTS.
- Handoff: the incoming agent gets `HandoffBriefing` and no `transfer_to` that turn; `tts.reconfigure` swaps the voice (D-TTS-3). `state.active_agent_id` and `handoff_count` are updated; the cap removes the tool. No `?` in the incoming first message sets `HandoffEvent.confirmed=False` and logs `handoff.unconfirmed`.
- Closing TTS and saving the turn is shielded: a cancel (barge-in) that lands there waits for the commit, so a finished turn is never lost.
- Failures: an LLM exception gives `ErrorEv(llm_failed)` then `APOLOGY_TEXT`; a TTS exception or a `TtsFailed` event gives `ErrorEv(tts_failed)`; an empty answer speaks `FALLBACK_TEXT` (length cut) or `APOLOGY_TEXT` (cap or refused handoff).
- Cancel (barge-in): `finally` persists what was heard (`SpokenTracker` = sentences whose first audio chunk was yielded), `interrupted=true`, and an estimated LLM row from `partial_units`. No `TurnDone` and no latency samples for a cut-off turn.

`turn_store.py` owns persistence. The pre-turn reads (`load_turn_context`), and the turn save inside `close_turn` are each one `db_retry` unit, so a transient DB error redoes the whole transaction (a run no longer `running` is already saved and is not rewritten; latency samples are written after the commit, outside the unit). It has `open_turn` (turn row and caller message), `close_turn` (assistant messages with the spoken text, `HandoffEvent`, `UsageEvent` rows for STT (audio forwarded, estimated), LLM per agent call and TTS (chars sent), turn latency columns, `LatencySample(source=live)` for eos, stt, llm, tts, e2e; a greeting writes llm, tts and ONE `greet` sample, never eos, stt or e2e). Response gap = `speech_end_at` to the first audio byte yielded; the first caller turn is the lowest `AgentRun.index` with `kind=caller`, and its `e2e` sample is stored with `first_turn=true`.

`tracing.py`: `CallTracer` writes one Langfuse trace per turn (`session_id` = conversation id) with manual generations; for English (`en-*`) calls the caller name (full and each word) is replaced by `[caller]`; for any other language, or text containing non-Latin letters, only `[N chars]` is sent. The system prompt is never sent, only counts. No-op without a client; tracing errors never break a call.

Tests: `tests/test_pipeline.py`, `tests/test_pipeline_handoff.py` (fakes in `tests/fakes/pipeline.py`). Live check: `scripts/live/check_turn.py` (VAP_LIVE=1, scratch Postgres database, 2 LLM calls, 400 chars).
