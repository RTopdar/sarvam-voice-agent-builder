---
type: Script
title: scripts/live_check_sarvam.py
description: Opt-in live check that Sarvam accepts every ModelParams field and both TTS speaker patterns.
resource: scripts/live_check_sarvam.py
tags: [script, sarvam, live, tts, llm]
status: stable
---

# scripts/live_check_sarvam.py

Agent config is validated offline against the documented Sarvam schema; this script is the live counterpart. It runs only with `RUN_LIVE=1` and `SARVAM_API_KEY` in the environment, and makes at most 3 calls: one short streamed `sarvam-105b` call with `temperature`, `top_p`, `max_tokens` and `reasoning_effort`, and two tiny TTS calls (a `bulbul:v4-flash` speaker with pace, pitch and loudness, and a `bulbul:v3` speaker). It prints PASS or FAIL per call, only the exception class on failure, and never the key. Exit code 0 all passed, 1 a call failed, 2 not enabled or no key. It is not part of `make test` or CI.

## Related
- [Sarvam config schemas](/doc/feature/schemas_sarvam_config.md)
- [Smoke script](/doc/feature/script_smoke.md)
