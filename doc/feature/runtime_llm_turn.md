---
type: Module
title: LLM turn streaming
description: One streamed model turn through create_agent with reasoning split, usage capture and transfer_to detection.
resource: src/vap/runtime/llm_turn.py
tags: [runtime, llm, streaming]
status: stable
---

# LLM turn streaming

`make_chat_model(agent, api_key)` builds `ChatSarvam(streaming=True, **agent.model_params)`; `stream_options` is dropped and never sent. `providers_for` builds the Sarvam sync/async clients once and passes them as `client=`/`async_client=`, keeping HTTP keep-alive across turns. `build_agent(model, tools, settings)` is `create_agent` plus `limit_middleware`, built per turn (about 1.5 ms, D-LLM-6); the system prompt is a `SystemMessage` in the input.

`stream_llm_turn(graph, messages, clock)` consumes `astream(stream_mode="messages")` and yields `ContentDelta`, at most one `HandoffRequested`, and always a last `LlmDone`.

- Only `content` is yielded (leading whitespace stripped from the first text). `reasoning_content` is counted, never yielded.
- Usage comes from the trailing chunk. Without it, tokens come from `count_tokens` and `estimated=True`. Reasoning tokens are `output - count_tokens(content)` and also flagged estimated (D-LLM-2).
- `ttft_ms` runs to the first content delta, not reasoning. `empty_due_to_length` flags `finish_reason == "length"` with no content.
- A `transfer_to` call is read from the assembled model message once its step ends (tool result or next message). The stream is then abandoned, so a mixed step never gets its second model call and the post-transfer reply is discarded (D-LLM-3).
- `partial_units(content_so_far, prompt_tokens_est)` gives estimated units for a cancelled stream; cancel is a plain task cancel (D-LLM-7).

A refused `transfer_to` (off-enum target, handoff cap or repeat) ends the loop with the refusal ToolMessage (D-LLM-4 correction). Its text is never yielded; `LlmDone.handoff_refused` and `refusal_reason` let the runner speak a canned line. On cancel no `LlmDone` is produced: the caller uses `partial_units` from the deltas it spoke. List-valued content joins only `text` blocks. The stream is wrapped in `aclosing`.

Not handled here: the canned apology when `ModelCallLimitMiddleware` ends the run with no answer.

Test double: `tests/fakes/chat.py` `ScriptedChat` plays scripted chunks per call and counts calls. Live check: `scripts/live/check_llm.py` (VAP_LIVE=1, 3 calls max).
