---
type: Incident
title: Web agent editor rejected valid Sarvam speakers
description: The agent editor's client-side speaker regex rejected speaker ids the catalog and API accept, blocking saves for those voices.
status: resolved
resource: web/src/features/agents/agentSchema.ts
tags: [web, voice, validation, agents]
---

# INC-004: Web agent editor rejected valid Sarvam speakers

Affects: [web_agents](/doc/feature/web_agents.md), [core_sarvam_voices](/doc/feature/core_sarvam_voices.md)

## Root cause

`agentSchema.ts` checked the speaker with two hard-coded regexes: `name_lang_style` for `bulbul:v4-flash` and a single lowercase word for `bulbul:v3`. Valid catalog speakers that did not match the pattern were rejected in the browser before the API saw them.

## Resolution method

Commit `2976a05`. The regex checks were removed from the client. The speaker dropdown, populated from the catalog, and the server-side check in `agent_service` are the source of truth. The schema test was updated.

## Final status

Resolved. The API still rejects speakers outside the catalog for the chosen model (422).
