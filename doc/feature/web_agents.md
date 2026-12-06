---
type: Module
title: Web agents feature
description: Agent editor with general, model, prompt and voice sections, plus template-based creation.
resource: web/src/features/agents
tags: [web, agent, admin]
status: stable
---

# Web agents feature

- `AgentEditorPage` (routes `apps/:appId/agents/new` and `apps/:appId/agents/:agentId`) composes four sections: `GeneralSection`, `ModelSection`, `PromptSection`, `VoiceSection`.
- `agentSchema.ts`: client validation of the agent payload, including voice and model params matching [schemas_sarvam_config](/doc/feature/schemas_sarvam_config.md).
- `agentsApi.ts`: endpoints from [api_routes_admin](/doc/feature/api_routes_admin.md).
- Prompt section shows the live [token meter](/doc/feature/web_prompt_meter.md); model section uses the [model picker](/doc/feature/web_models.md).

## UI (redesign)

Sections sit under plain headings (General, Prompt, Language and voice, Model) in a two-column grid with a sticky token-meter rail. A `SaveBar` appears when the form is dirty (always for a new agent); Make orchestrator and Deactivate live in a Danger zone card.
