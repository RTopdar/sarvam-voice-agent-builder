---
type: Module
title: Conversation repository
description: Queries for conversations, messages, turn indexes and the per-conversation turn bundle.
resource: src/vap/repositories/conversations.py
tags: [repository, conversation]
status: stable
---

# Conversation repository

- `get_for_user(session, conversation_id, user_id)` returns the conversation only if it belongs to the user (AGENTS.md rule 5); `get_any` is for admin routes only.
- `list_conversations(session, *, user_id, app_id, limit, offset)` newest first; either filter may be `None`.
- `recent_messages(session, conversation_id, limit)` the last `limit` messages, oldest first.
- `next_turn_index(session, conversation_id)` is `max(index) + 1`, or 0.
- `caller_turns_before(session, conversation_id, index)` counts earlier caller turns (0 marks the first input).
- `turn_counts` / `interrupted_counts(session, conversation_ids)` are grouped counts for list summaries (no N+1).
- `turn_bundle(session, conversation_id)` returns a `TurnBundle` of messages, turns, usage, handoffs and tool calls.

## Related

- [Conversation models](/doc/feature/models_conversation.md)
- [Ledger models](/doc/feature/models_ledger.md)
