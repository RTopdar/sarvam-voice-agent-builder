---
type: Module
title: Web prompt token meter
description: Live token meter showing per-layer prompt token counts from the prompt preview endpoint, debounced while editing.
resource: web/src/features/prompt
tags: [web, prompt, tokens, admin]
status: stable
---

# Web prompt token meter

- `TokenMeter` shows the layers and total from `promptApi.ts`, which posts to `/admin/prompt-preview` ([service_prompt](/doc/feature/service_prompt.md)).
- Input is debounced with `hooks/useDebouncedValue.ts` so typing does not flood the API.
- Used inside the [agent editor](/doc/feature/web_agents.md).

## UI (redesign)

Rail shows total as a large tabular number, a segmented bar and a swatch per layer (chart slots 1-4).
