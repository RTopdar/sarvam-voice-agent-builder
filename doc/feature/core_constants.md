---
type: Module
title: Core constants
description: Shared platform constants: default chat model and latency probe prompts, token cap and timeouts.
resource: src/vap/core/constants.py
tags: [core, constants, latency]
status: stable
---

# Core constants

- `DEFAULT_MODEL = "sarvam-105b-conversations"`, the default for new agents (no reasoning tokens seen in the spike).
- Probe settings: `PROBE_PROMPTS` (three prompts of rising length), `PROBE_MAX_TOKENS = 1024` (reasoning models spend about 300 tokens before the first content token), `PROBE_TIMEOUT_S = 30`, `PROBE_TOTAL_TIMEOUT_S = 300`. Used by [service_latency_probe](/doc/feature/service_latency_probe.md).
- `STT_MODEL = "saaras:v4"`; `PRICE_MODEL_ID` maps API model ids to price-row ids (`saaras:v4` to `saaras`, others map to themselves); `VAD_MODEL_ID = "silero-vad"`.
