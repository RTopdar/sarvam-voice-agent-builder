---
type: Module
title: Voice providers (STT, TTS, stubs)
description: Provider protocols, Sarvam realtime STT and streaming TTS adapters, offline stubs and providers_for selection.
resource: src/vap/voice/protocols.py
tags: [voice, stt, tts, sarvam, stub]
status: stable
---

# Voice providers

`protocols.py` defines `SttSession` / `TtsSession`, the event dataclasses and `tts_config_for(agent, language, rate)`. Settings: `voice_providers` (`sarvam` or `stub`), `tts_sample_rate` (24000), `stt_stream_type` (`fast`). `stubs.providers_for(settings)` returns `(SttFactory, TtsFactory, ChatModelFactory)`; sarvam mode needs `SARVAM_API_KEY`.

## STT: [sarvam_stt](/src/vap/voice/sarvam_stt.py)

`saaras:v4`, `endpointing=manual` (D-STT-2). The socket opens lazily at `begin_utterance` and reopens after a drop; utterance ids stay unique across reconnects. Audio is base64 PCM in frames of at most 16000 bytes. Partials replace the live line (D-STT-1). `SttClosed.billed_audio_s` comes from `session.end` (D-STT-4); the server keeps the socket open after it, so the reader stops there. A fatal provider error also emits `SttClosed(error=code)`. Errors are logged by code or class name only.

## TTS: [sarvam_tts](/src/vap/voice/sarvam_tts.py)

`linear16` at `tts_sample_rate`, `send_completion_event=True`, `flush()` after every `speak` (D-TTS-1/4/6). `speak` raises `ValueError` at 500 chars or more. One socket per session, pinged every 30 s. The factory starts the connect immediately (`prewarm`), so it overlaps the LLM's time to first token; `close`/`reconfigure` cancel an unfinished one. `reconfigure(cfg)` drops the socket, ends running `audio()` iterators and reconnects lazily: use it for a handoff voice change (D-TTS-3) and barge-in (D-TTS-5); call `audio()` again afterwards. A dead socket or provider error with sentences pending emits one `TtsFailed(reason)`; the pipeline reports `ErrorEv(tts_failed)` and ends the turn.

## Connect retry

`voice/connect_retry.py` `open_socket` retries the STT and TTS socket connect only (tenacity, 3 attempts, exponential backoff up to 1 s) on network errors, 429 and 5xx; auth errors are not retried. Nothing sent or received is ever replayed.

## Chunker and stubs

[chunker](/src/vap/voice/chunker.py): `SentenceChunker.push/flush` splits at `. ! ? । ॥` plus whitespace and at newlines, skips `Rs.`-style abbreviations (ASCII list only) and decimals, and hard-splits at 480 chars. [stubs](/src/vap/voice/stubs.py): `StubStt` (final `stub transcript`), `StubTts` (10 ms of zero PCM per char, records `spoken`), `EchoChatModel`.

Live checks: `scripts/live/check_stt.py`, `scripts/live/check_tts.py` (`VAP_LIVE=1`, spend-guarded).
