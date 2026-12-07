---
type: Incident
title: Dead TTS reported as a successful turn
description: When the TTS socket died with sentences pending, the pipeline treated the turn as complete, so the caller heard nothing and no error was reported.
status: resolved
resource: src/vap/runtime/pipeline.py
tags: [voice, tts, pipeline, error-handling]
---

# INC-003: Dead TTS reported as a successful turn

Affects: [runtime_pipeline](/doc/feature/runtime_pipeline.md), [voice_providers](/doc/feature/voice_providers.md)

## Root cause

The TTS session had no failure event. A dead socket or provider error with sentences still pending looked like a finished segment, so the pipeline counted it as done and the turn ended without speech and without an error.

## Resolution method

Commit `38972c1`. Added `TtsFailed(reason)` to `voice/protocols.py`. The Sarvam TTS adapter emits it when a sentence will never be voiced. The pipeline handles it and reports `ErrorEv(tts_failed)`, then ends the turn. Provider socket connects for STT and TTS now retry on network errors, 429 and 5xx through `voice/connect_retry.py` (auth errors are not retried, and no audio is replayed). Tests were added in `tests/test_pipeline.py` and `tests/test_sarvam_adapters.py`.

## Final status

Resolved in code and tests. Not verified against a live TTS outage.
