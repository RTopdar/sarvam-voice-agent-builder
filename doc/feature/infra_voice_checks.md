---
type: Module
title: Voice end-to-end test and live checks
description: Stub-provider call over the real WebSocket handler, the smoke --ws step and the capped live-check runner.
resource: tests/test_voice_e2e.py
tags: [voice, testing, live, spend]
status: stable
---

# Voice end-to-end test and live checks

`tests/test_voice_e2e.py` drives one call through [the WebSocket handler](/doc/feature/api_ws_conversations.md) with stub STT/TTS, scripted chats, real Silero VAD on the fixture and SQLite: greeting, caller turn with handoff, barge-in during playback, barge-in on a still-streaming answer, `end`. It then checks the [conversation API](/doc/feature/api_conversations.md), latency samples, that no audio column exists and that the caller name never reaches Langfuse.

Known gap: `CallSession` passes `eos_ms=None`, so calls write no `eos` latency sample. The test pins this with `EOS_RECORDED = False`; flip it when fixed.

`scripts/live/run_all.py` (`make live`) runs every `scripts/live/check_*.py` under one INR 15 cap; a check that dies without reporting spend counts as its INR 1 cap. `check_ws_call.py` and `scripts/smoke.py --ws` share one WebSocket call driver. The server, not the client, picks stub or Sarvam providers.
