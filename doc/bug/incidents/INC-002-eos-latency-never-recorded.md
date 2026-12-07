---
type: Incident
title: End-of-speech latency sample never recorded
description: The eos latency stage was always empty on real calls because the call session passed None to the turn instead of the measured end-of-speech delay.
status: resolved
resource: src/vap/runtime/call_session.py
tags: [voice, latency, runtime, metrics]
---

# INC-002: End-of-speech latency sample never recorded

Affects: [runtime_call_session](/doc/feature/runtime_call_session.md), [service_latency](/doc/feature/service_latency.md)

## Root cause

`CallSession` computed the VAD hangover (last voiced frame to declared end of speech) when `SpeechFinished` arrived, but did not store it. When the final transcript started the caller turn, `TurnInput` received `None` for `eos_ms`, so no `eos` latency sample was written for real calls.

## Resolution method

Commit `029daa4`. The hangover is stored in `_eos_ms` on `SpeechFinished` and passed to `TurnInput`. Tests touched: `tests/test_call_session.py`, `tests/test_voice_e2e.py`.

## Final status

Resolved in code and tests. Not yet confirmed against a live call (see the manual voice QA checklist).
