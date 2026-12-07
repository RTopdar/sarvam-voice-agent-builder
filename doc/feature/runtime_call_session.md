---
type: Module
title: Call session
description: One voice call - greeting, caller audio to turns, barge-in and call limits, behind a send callback.
resource: src/vap/runtime/call_session.py
tags: [voice, runtime, barge-in]
status: stable
---

# Call session

`CallSession(deps, state, audio_in, send)` is transport-agnostic: `send(ServerEvent | bytes)` is the only output. `start()` sends `Ready` and starts the greeting turn; `on_audio(pcm)` feeds `AudioIn`; `end(reason)` is idempotent and records `ended_at`, `ended_reason`, `duration_ms`, then sends `CallEnded`; `wait_closed()` returns the reason.

- One turn task at a time, running `run_turn` under `aclosing` and forwarding its output to `send`.
- A final transcript starts a caller turn (`stt_audio_ms` is the forwarded audio since the last billed turn; it counts as billed only once the turn row is opened, so a turn that never opens leaves its audio to the next one; `eos_ms` is the VAD hangover, last voiced frame to declared end of speech, and feeds the `eos` latency sample).
- `end()` bills STT audio that no turn carried (after the last final) as one extra STT `UsageEvent` on the last opened turn (the greeting if no other), from the billed seconds `AudioIn.close()` returns (forwarded audio, `estimated`, when the provider reported none). `close()` is bounded by `STT_CLOSE_TIMEOUT_S` (5 s); on timeout `AudioIn.abort()` runs and the forwarded audio is billed as an estimate.
- Barge-in: when `audio_in.speech_ms >= barge_in_min_speech_ms` while a turn runs or `clock() < playing_until`, the turn task is cancelled (the pipeline persists the truncated `interrupted` message and estimated usage itself) and only `AudioStop(barge_in)` is sent, once. `on_audio` does not wait for the cancelled turn to close TTS and save, so the socket receive loop keeps running; the next caller turn (in the event reader) and `end()` do wait for it, which keeps DB writes in turn order. `playing_until` accumulates the duration of audio sent, so client-side playback after the turn finished still counts. Shorter speech (echo) does not interrupt.
- `SttFailed` becomes `ErrorEv(stt_unavailable)`; the call continues.
- Watchdogs use `asyncio.timeout`: `voice_max_call_s` ends with `max_duration`; `voice_idle_timeout_s` without caller speech ends with `idle`.

Settings: `voice_max_call_s` (900), `voice_idle_timeout_s` (60), `barge_in_min_speech_ms` (300).
Limit: TTS is closed per turn by the pipeline, so a reconnect follows every barge-in (D-TTS-5).
