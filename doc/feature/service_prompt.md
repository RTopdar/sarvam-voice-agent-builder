---
type: Service
title: Prompt composition and token meter
description: Composes the layered system prompt for a preview and counts tokens with tiktoken for the admin token meter.
resource: src/vap/services/prompt_service.py
tags: [service, prompt, tokens, admin]
status: stable
---

# Prompt composition and token meter

## Purpose

Backs `POST /api/v1/admin/prompt-preview` ([api_routes_admin](/doc/feature/api_routes_admin.md)). Returns the layers of the static prompt and their token counts.

## Behaviour

- `compose_static_layers(app_instruction, instructions, tone)` builds ordered `Layer`s: app general instruction, agent instructions, tone, then [platform rules](/doc/feature/prompts_platform.md).
- `count_tokens` uses a lazily loaded tiktoken encoder; `warm_encoder()` preloads it from the app lifespan in `main.py` (10 s timeout; failure is logged). Requests return 503 only if the load fails again, or if waiting for the encoder lock or load thread times out; both raise `TokenizerUnavailable`.
- `build_preview` loads the app and returns a `PromptPreview`. Token counts are an estimate, not Sarvam's usage.
