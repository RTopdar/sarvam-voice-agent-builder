# Spike: create_agent + ChatSarvam streaming, handoff, limits

Script: `scripts/spikes/agent_stream.py` (`VAP_LIVE=1`, guard cap 25 LLM calls, used 8; `max_tokens=300`; no `stream_options`).
Stack at the time: langchain 1.5.2, langchain-core 1.9.1, langgraph 1.2.25, langchain-sarvam 0.1.2.
The deterministic cases (invalid target, mixed tool steps, limit middleware) use a fake chat model, so they cost nothing and are repeatable. Live calls confirm the Sarvam parts.

## Source facts
- `factory.py` `_make_tools_to_model_edge`: after a tools step the loop exits only when every executed client-side tool call has `return_direct=True`. Otherwise it goes back to the model.
- `ToolCallLimitMiddleware(exit_behavior="continue")` blocks over-limit calls with an error `ToolMessage` ("Tool call limit exceeded. Do not make additional tool calls."). `"end"` adds an AI message and jumps to end, `"error"` raises `ToolCallLimitExceededError`.
- `ModelCallLimitMiddleware` exists (`exit_behavior` is `"end"` or `"error"` only).
- `ChatSarvam._create_usage_metadata` builds only `input_tokens`, `output_tokens`, `total_tokens`. No `input_token_details` and no `output_token_details`.

## Results
- Streaming: `stream_mode="messages"` yields `(AIMessageChunk, metadata)`. On `sarvam-105b`, 43 chunks: 39 carry `additional_kwargs["reasoning_content"]`, 3 carry `content` (`"\n"`, `"2 plus 2"`, `" equals 4."`), first content at 691 ms. On `sarvam-105b-conversations`, 5 chunks, 0 reasoning, 3 content chunks, first content at 298 ms. `updates` gives whole messages per node (1 event), `values` gives full state (2 events), neither is incremental.
- Usage: one chunk with `content == ""` and `usage_metadata`, second to last chunk of the stream (index 41 of 43; 3 of 5). 105b: input 112, output 112 (reasoning is inside output). conversations: input 116, output 8. Token detail fields are absent.
- Handoff, live: with only `transfer_to` called, the stream was model node then tools node, 1 model call, args complete (`target`, `issue_summary`, `announcement`). With a model that emitted `lookup` and `transfer_to` in the same step, both tools ran and the loop went back to the model (2 model calls, an extra reply after the transfer). The fake model gave the same.
- Invalid target (`Literal["billing","support"]`): the loop is not exited. The tool is not run. The ToolMessage has `status="error"` and text "Input should be 'billing' or 'support'", then the model is called again. A live model asked for a "marketing" transfer did not call the tool at all.
- Limits: `run_limit=1, exit_behavior="continue"` gave error ToolMessages for the blocked calls (placed before the executed call's message), the run continued and the model wrote a normal final answer mentioning the failed lookups. No exception. `thread_limit=1` across two separate `ainvoke` calls without a checkpointer reset each time (both ran the tool). `ModelCallLimitMiddleware(run_limit=1, exit_behavior="end")` ended after the first model call with the tool results and no final answer.
- Build time: `create_agent` with 2 tools and one middleware, 50 builds: p50 1.55 ms, p95 1.78 ms, slowest 2.72 ms. No network at build.
- Cancel: cancelling the consuming task after 3 chunks finished in 0.3 ms with no leaked asyncio task and no warnings after 1 s plus a gc pass. Not checked at socket level, so "HTTP stream closed" rests on the absence of leaks.

## Dependency note
`langchain` was removed earlier, `create_agent` lives there. `uv add langchain` with the old lock resolved to langchain 1.1.2 with langchain-core 1.1.0 and langgraph-checkpoint 4.3.2, which fails on import (`Reviver.__init__() got an unexpected keyword argument 'allowed_objects'`). langchain-core 1.2 or later needs langsmith, which needs `uuid-utils<1`, but the project required `uuid-utils>=1.3.0`. Fix: `uuid-utils>=0.20.0` (we only call `uuid7()`, available in 0.20) and `langchain>=1.2`.
