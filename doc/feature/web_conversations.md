---
type: Module
title: Web conversations and response-gap view
description: Conversation list and detail pages, plus the plain-language health summary and per-stage response-gap card on the latency page.
resource: web/src/features/conversations
tags: [web, conversations, latency, ux]
status: stable
---

# Web conversations

- `ConversationsPage` (`/conversations`): app filter, paging (20 per page), an Interruptions column (`interrupted_turns`), cost as rupees or "price unknown" (never 0), row click opens the detail. Shows `HealthSummary` on top.
- `ConversationDetailPage` (`/conversations/:id`): message timeline (agent names, Interrupted tags, tokens), handoffs with a Confirmed flag, an "Interrupted turns" `StatCard` (interrupted turns record no timing), and `TurnTable` (greeting, end of speech, STT, LLM first word, voice first sound, response gap, cost per stage). API: [api_conversations](/doc/feature/api_conversations.md).
- `latency/HealthSummary`: "How is my agent doing?" (greeting time, end-of-speech time, First reply and Later replies response gap, "no data yet" when null) with a verdict per metric as text (OK, borderline, too slow) plus a "What to try" hint, info tooltips, and a "What do these numbers mean?" panel (p50, p90, 1 s budget, each number and interruptions). Empty state links to `/talk`.
- `latency/GapBreakdownCard`: p50/p90 for greet, eos, stt, llm, tts and first/later replies (`first_turn`/`later_turns`) from `GET /admin/latency?source=live`; hidden without live rows; later replies flagged when `over_budget` (which judges later-turn p90 only).
- See [web_latency](/doc/feature/web_latency.md).
