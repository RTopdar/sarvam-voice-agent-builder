---
type: Module
title: Handoff tool and guarded tools
description: transfer_to handoff tool with per-call target roster, idempotent loop-guarded tool wrapper and tool/model call limits.
resource: src/vap/runtime/handoff.py
tags: [runtime, handoff, tools]
status: stable
---

# Handoff tool and guarded tools

## Handoff (`runtime/handoff.py`)

`allowed_targets(agent, roster)` is hub and spoke: the orchestrator maps active department slugs to agents, a department maps only `orchestrator`. The roster is the app's active agents read at call time (`repositories.agents.list_agents`), so a newly added department such as `bangla-support` is a valid target on the next turn.

`make_transfer_tool(targets)` builds `transfer_to(target, issue_summary, announcement)` with `return_direct=True` and `target` a `Literal` of the slugs. An off-enum target fails schema validation and the loop continues with an error ToolMessage (D-LLM-4); the model-call cap bounds retries. `tools_for_turn` omits it when `handoff_allowed` is false (incoming agent in the same turn, or the per-conversation handoff cap reached).

The turn runner must detect `transfer_to` itself: a mixed step does not exit the loop (D-LLM-3).

## Guarded tools (`runtime/tools.py`)

`guard_tool(tool, ctx, side_effecting=...)` writes one `ToolCall` row per call. Key is a sha256 of conversation, run (read-only) or `conv` (side-effecting), name, canonical args and `request_id`; an identical key returns the stored result with `cached_hit`. The same name and args more than `tool_loop_repeat_limit` times in a turn is refused. Over the per-conversation cap the tool returns "Tool limit reached; answer without tools." Tool exceptions are recorded and replaced with a generic message.

`limit_middleware(settings, conversation_calls_used=0)` returns `ToolCallLimitMiddleware(run_limit, "continue")`, where `run_limit` is the smaller of the per-turn cap and the conversation budget left, and `ModelCallLimitMiddleware(run_limit, "end")`. Caps live in `Settings` (`max_tool_calls_per_turn`, `max_tool_calls_per_conversation`, `max_model_calls_per_turn`, `max_handoffs_per_conversation`, `tool_loop_repeat_limit`).
