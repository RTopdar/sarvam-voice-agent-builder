---
type: Module
title: Talk to an agent page
description: Browser voice-call page for ready apps with plain-language status, live transcript, handoff and latency chips.
resource: web/src/features/talk/TalkPage.tsx
tags: [web, voice, ui, accessibility]
status: stable
---

# Talk to an agent page

Route `/talk` and `/talk/:appId` (admin-guarded, sidebar "Talk to an agent", also "Talk to this app" on the app detail page and "Talk to an app" on the Apps list). Built on the [web_call_client](/doc/feature/web_call_client.md) library.

- `useCall.ts` owns `CallController` (with a capture wrapper that feeds the mic level meter), the transcript reducer, the phase (listening, thinking, speaking), the current speaker and the call timer.
- `AppPicker.tsx`: native select; apps that are not ready are disabled and labelled "needs an orchestrator"; shows the answering agent with voice and languages.
- `CallControls.tsx`: Start/End, an always-visible plain status line (`Connecting…`, `Listening — speak now`, `Agent is thinking…`, `Agent is speaking — talk to interrupt`, `Call ended`), mic meter, `mm:ss / mm:ss` timer, actionable error alert.
- `TranscriptPane.tsx`: `role=log` (polite live region); italic partial, caller bubbles, agent bubbles with `white-space: pre-wrap`, handoff banner `from → to` plus announcement, "interrupted" tag.
- `TurnChips.tsx`: per-turn chips (cost or "price unknown", gap, LLM TTFT, tokens) with plain tooltips, a latest-timings strip (greeting, end of speech detected, first reply sound) and a collapsible "What do these numbers mean?".
- First run with no ready app shows an empty state linking to the Demo Bank app (or the first app, or app creation).
