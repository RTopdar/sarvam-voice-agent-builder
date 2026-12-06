---
type: Module
title: Sarvam config schemas
description: Validates agent model params and voice config against Sarvam's shapes, so invalid agents are rejected at the API.
resource: src/vap/schemas/sarvam_config.py
tags: [schema, sarvam, validation]
status: stable
---

# Sarvam config schemas

- `ModelParams`: `temperature` 0–2, `top_p` 0–1, `max_tokens` 1–131072, `reasoning_effort` (string, max 20). Keyword args accepted by `ChatSarvam`.
- `VoiceConfig`: `model` is `bulbul:v4-flash` or `bulbul:v3`; `pace` 0.5–2.0, `pitch` and `loudness` (the last two only on v4-flash). Speaker name pattern depends on the model (v4: `name_lang_style`, v3: lowercase word).

Used by [models_agent](/doc/feature/models_agent.md) validation and [service_agent](/doc/feature/service_agent.md).
