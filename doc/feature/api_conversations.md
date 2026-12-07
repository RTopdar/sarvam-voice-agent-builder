---
type: Module
title: Conversation history API
description: User-scoped and admin read endpoints for conversations, turns, usage, handoffs and cost.
resource: src/vap/api/v1/conversations.py
tags: [api, conversations, ledger, admin]
status: stable
---

# Conversation history API

- `GET /api/v1/conversations` and `/{id}`: the current user's rows only; another user's id returns 404.
- `GET /api/v1/admin/conversations?app_id=&user_id=&limit=&offset=` and `/{id}`: all users, superuser only (`admin_conversations.py`, covered by the admin authz parametrization).
- `limit` 1-200 (default 50), `offset` >= 0, else 422. Newest first.

`conversation_service` builds `ConversationSummary` (turn count, `interrupted_turns`, cost, `price_known`) and `ConversationDetail` (messages, turns with `TurnLatency` and usage items, handoffs with agent names, tool calls). Cost is `sum_cost` over usage rows: `None` and `price_known=false` when any row is unpriced, never a partial sum. Reads use `db_retry`. Tool call args and results, caller audio and partial transcripts are not exposed; the only caller identity is `user_id` (no names or emails).
