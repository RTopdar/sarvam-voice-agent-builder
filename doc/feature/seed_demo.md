---
type: Module
title: Demo seed
description: One-time seed of a ready demo app ("Demo Bank Support") with five agents and three prompt templates.
resource: src/vap/seed/demo.py
tags: [seed, demo, onboarding]
status: stable
---

# Demo seed

`seed_bengali_agent(session)` is a second, separate step that the CLI runs after `seed_demo`. It adds agent `bangla-support` to an existing `demo-bank` app and returns 1, or returns 0 if the app is missing or an agent with that slug exists in any state (so a deactivated one is never re-created). It is not part of `seed_demo`, so the once-only guard of `seed_demo` is unchanged.

`seed_demo(session, catalog=None)` returns counts `{templates, apps, agents}` and goes through the service layer, so schema validation applies. The reasoning-effort catalog check is skipped (`catalog=None`; the demo sets no `reasoning_effort`).

**Once only.** If an app with slug `demo-bank` exists in any state (active or deactivated), nothing is created and all counts are 0, so deleted agents or a deactivated demo are never re-created and nothing duplicates. The app is created first: its unique slug is the guard, and a concurrent loser (`AppSlugTaken`) no-ops. If a later step fails, the already committed rows are removed by hand and the error is re-raised, so a retry works. A hard process kill midway can still leave a partial demo.

Content: templates "Warm and concise" and "Formal and precise" (tone), "Verify before acting" (instructions; a template with the same kind and name is skipped). App `demo-bank`, language `en-IN`. Agents `front-desk` (orchestrator, hands off with `transfer_to`), `billing`, `tech-support`, `collections`, all `en-IN`/`hi-IN`, model `sarvam-105b-conversations`, temperature 0.5, max_tokens 512, each with a distinct `bulbul:v4-flash` speaker confirmed in the `sarvamai` SDK literals (`ishita_enhi_customer`, `shubh_enhi_banking`, `simran_enhi_customer`, `shalini_enhi_customer`).

Agent `bangla-support` ("Bangla Support (বাংলা)", not an orchestrator): languages `bn-IN`, `en-IN`, instructions in English that require Bengali-script replies, same model and params, voice `roopa_bn_conversational` (`bulbul:v4-flash`, a speaker in the `sarvamai` SDK literals tagged `bn`).

The orchestrator's hand-off roster is not built from the DB yet: the `transfer_to` tool is not implemented in `src/vap`, and `front-desk` names its targets in its instructions. So `bangla-support` is not reachable by hand-off until a roster is wired or `front-desk` is edited by an admin.

Run via [cli_admin_commands](/doc/feature/cli_admin_commands.md); [script_dev](/doc/feature/script_dev.md) calls it on every start (safe).
