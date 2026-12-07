---
type: Module
title: Web conversations and response-gap view
description: Conversation list and detail pages, plus the plain-language health summary and per-stage response-gap card on the latency page.
resource: web/src/features/conversations
tags: [web, conversations, latency, ux]
status: stable
---

# Web conversations

- `ConversationsPage` (`/conversations`): app filter, paging (20 per page), cost as rupees or "price unknown" (never 0), row click opens the detail. Shows `HealthSummary` on top.
- `ConversationDetailPage` (`/conversations/:id`): message timeline (agent names, Interrupted tags, tokens), handoffs with a Confirmed flag, interruption count, and `TurnTable` (greeting, end of speech, STT, LLM first word, voice first sound, response gap, cost per stage). API: [api_conversations](/doc/feature/api_conversations.md).
- `latency/HealthSummary`: "How is my agent doing?" with a verdict per metric as text (OK, borderline, too slow) plus a "What to try" hint, info tooltips, and a "What do these numbers mean?" panel (p50, p90, 1 s budget). Empty state links to `/talk`.
- `latency/GapBreakdownCard`: p50/p90 for greet, eos, stt, llm, tts, e2e from `GET /admin/latency?source=live`; hidden without live rows; e2e p90 flagged when `over_budget`.
- Known gap: the latency API has no first-turn versus later-turn split; per-turn gaps are visible in the detail turn table. Conversation summaries carry no interruption count; the detail page counts it from turns. See [web_latency](/doc/feature/web_latency.md).
