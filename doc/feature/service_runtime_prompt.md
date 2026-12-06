---
type: Module
title: Runtime prompt layering
description: Builds the per-call system prompt (platform, app, agent, tone, caller, handoff briefing), the orchestrator department roster and the history window.
resource: src/vap/services/runtime_prompt.py
tags: [prompt, runtime, handoff]
status: stable
---

# Runtime prompt layering

## Purpose

`build_system_prompt(app, agent, caller, briefing, roster=())` reuses `compose_static_layers` from [service_prompt](/doc/feature/service_prompt.md) and appends a caller layer and an optional handoff briefing. The static prefix is identical across callers so Sarvam prompt caching applies. `PromptParts` splits tokens into static, caller and briefing; static is the remainder so the three sum to the token count of the full text.

## Department roster

For the orchestrator only, the agent layer ends with a list of active non-orchestrator agents (name, slug, first line of description), built from the app's agents at call time. Agents added later (for example `bangla-support`) are reachable without editing instructions. The caller must pass the app's agents as `roster`.

## History

`history_messages(messages, window)` keeps the last `window` user/assistant messages, skipping interrupted partials, tool and system rows. `GREETING_CUE` is the human input of the greeting turn and is never stored.

Caller name is only placed in the prompt for the call; it is not logged here. Rules: [prompts_platform](/doc/feature/prompts_platform.md).

## Hardening and limits

- Caller name, briefing text and roster fields are untrusted: collapsed to one line, control characters stripped, length-capped, and briefing lines are quoted as "untrusted data". The roster only includes agents of the same app.
- `PromptParts.text` contains the caller name; never send it to Langfuse or logs, use the token counts only. `static_tokens` is counted from the static prefix directly.
- The admin prompt preview omits the roster, so runtime tokens can exceed the preview.
- Token counts use tiktoken, not Sarvam's tokenizer, so Indic text is undercounted.
- `history_messages` returns nothing for `window <= 0` and never starts with an assistant message.
