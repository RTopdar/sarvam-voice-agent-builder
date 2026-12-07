"""The LLM step of a turn: a LangChain agent on Sarvam, streamed as text deltas plus a handoff request.

Where it sits: after STT produced the caller's text and before TTS. `stream_llm_turn` turns the
model's stream into `ContentDelta`s (text to speak), at most one `HandoffRequested`, and a final
`LlmDone` carrying usage for the ledger.
"""

import time
from collections.abc import AsyncGenerator, AsyncIterator, Callable
from contextlib import aclosing
from dataclasses import dataclass
from typing import Any, cast

from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessageChunk, BaseMessage, ToolMessage
from langchain_core.tools import BaseTool
from langchain_sarvam import ChatSarvam
from langgraph.graph.state import CompiledStateGraph
from pydantic import SecretStr

from vap.core.config import Settings
from vap.models.agent import Agent
from vap.runtime.handoff import HANDOFF_OK
from vap.runtime.tools import limit_middleware
from vap.services.ledger_service import Units
from vap.services.prompt_service import count_tokens

CompiledAgent = CompiledStateGraph[Any, Any, Any, Any]
MS = 1000


@dataclass
class ContentDelta:
    """A piece of the reply text to speak, in arrival order."""

    text: str


@dataclass
class HandoffRequested:
    """The model asked to transfer the caller to `target` (an agent slug)."""

    target: str
    issue_summary: str
    announcement: str


@dataclass
class LlmDone:
    """Last event of a pass: usage for billing, timings, and why the reply was empty or refused."""

    units: Units
    ttft_ms: int | None
    total_ms: int
    estimated: bool
    empty_due_to_length: bool
    handoff_refused: bool = False  # transfer_to ended the loop with a refusal; the runner decides what to say
    refusal_reason: str = ""


LlmEvent = ContentDelta | HandoffRequested | LlmDone


def make_chat_model(agent: Agent, api_key: SecretStr, **clients: Any) -> BaseChatModel:
    """Chat model for one agent, with its model parameters.

    `clients` (client=, async_client=) are reused across passes; without them each call builds its own.
    """
    # D-LLM-2: stream_options is dropped; usage still arrives on a trailing chunk
    params = {k: v for k, v in agent.model_params.items() if k != "stream_options"}
    fields: dict[str, Any] = {"model_name": agent.model_name, "streaming": True, "sarvam_api_key": api_key}
    return ChatSarvam(**fields, **params, **clients)


def build_agent(
    model: BaseChatModel, tools: list[BaseTool], settings: Settings, conversation_calls_used: int = 0
) -> CompiledAgent:
    """LangChain agent loop with the tool-call and model-call caps applied for this turn."""
    # built per turn, not cached: about 1.5 ms (D-LLM-6); the system prompt travels in the input messages
    middleware = limit_middleware(settings, conversation_calls_used=conversation_calls_used)
    return create_agent(model, tools=tools, middleware=middleware)


def partial_units(content_so_far: str, prompt_tokens_est: int) -> Units:
    """Estimated units for a cancelled stream (barge-in): no usage chunk arrived."""
    return Units(input_tokens=prompt_tokens_est, output_tokens=count_tokens(content_so_far))


def _transfer(message: AIMessageChunk | None, failed: set[str]) -> tuple[str, HandoffRequested] | None:
    """The message's transfer_to call, unless its tool result was an error (the loop went on, D-LLM-4).

    Returns the call id with the request, so the caller can match it to the tool result.
    """
    for call in message.tool_calls if message else []:
        if call["name"] != "transfer_to" or call["id"] in failed:
            continue
        a = call["args"]
        if a.get("target"):
            summary, line = a.get("issue_summary", ""), a.get("announcement", "")
            return call["id"] or "", HandoffRequested(a["target"], summary, line)
    return None


def _text(content: str | list[str | dict[str, Any]]) -> str:
    if isinstance(content, str):
        return content
    blocks = [{"type": "text", "text": b} if isinstance(b, str) else b for b in content]
    return "".join(str(b.get("text", "")) for b in blocks if b.get("type") == "text")


async def stream_llm_turn(
    graph: CompiledAgent, messages: list[BaseMessage], clock: Callable[[], float] = time.monotonic
) -> AsyncIterator[LlmEvent]:
    """Stream one turn: content deltas only, a handoff ends the turn (D-LLM-3), LlmDone always last.

    On cancel (barge-in) no LlmDone is produced: the caller records usage via `partial_units` from the
    deltas it actually spoke.
    """
    start = clock()
    ttft_ms: int | None = None
    spoken = ""
    reasoning_chars = 0
    in_tokens = out_tokens = 0
    got_usage = length_cut = False
    current: AIMessageChunk | None = None  # the model message being assembled, to read its tool calls
    failed: set[str] = set()  # tool call ids whose result was an error
    handoff: HandoffRequested | None = None
    refusal = ""
    spoken_at_refusal = 0

    async with aclosing(
        cast(AsyncGenerator[Any, None], graph.astream({"messages": messages}, stream_mode="messages"))
    ) as stream:
        async for chunk, _meta in stream:
            if isinstance(chunk, ToolMessage):
                if chunk.name != "transfer_to":
                    continue
                if chunk.status == "error" or chunk.content != HANDOFF_OK:
                    # a refused return_direct transfer ends the loop; its text is never agent speech
                    failed.add(chunk.tool_call_id)
                    refusal, spoken_at_refusal = str(chunk.content), len(spoken)
                    continue
                found = _transfer(current, failed)
                if found and found[0] == chunk.tool_call_id:
                    handoff = found[1]
                    break
                continue
            if not isinstance(chunk, AIMessageChunk):
                continue
            if current is not None and chunk.id != current.id:
                # a new model message began: the previous one is complete, so check its tool calls
                if found := _transfer(current, failed):
                    handoff = found[1]
                    break
                current = None
            current = chunk if current is None else current + chunk
            # reasoning is counted for billing only; it is never spoken (D-LLM-1)
            reasoning_chars += len(str(chunk.additional_kwargs.get("reasoning_content") or ""))
            length_cut = length_cut or chunk.response_metadata.get("finish_reason") == "length"
            if chunk.usage_metadata:  # D-LLM-2: usage comes on a trailing chunk with empty content
                got_usage = True
                in_tokens += chunk.usage_metadata["input_tokens"]
                out_tokens += chunk.usage_metadata["output_tokens"]
            text = _text(chunk.content)
            if not spoken:
                text = text.lstrip()
            if text:
                if ttft_ms is None:
                    ttft_ms = int((clock() - start) * MS)
                spoken += text
                yield ContentDelta(text)
    if len(spoken) > spoken_at_refusal:
        refusal = ""  # the loop went on and the model spoke: nothing for the runner to cover
    if handoff is None and (found := _transfer(current, failed)):
        handoff = found[1]
    if handoff:
        yield handoff

    estimated = not got_usage
    if not got_usage:
        out_tokens = count_tokens(spoken)
    # approximation: tool-call argument tokens count as reasoning, and hidden reasoning that was not
    # streamed (no reasoning_content) counts 0
    reasoning = max(out_tokens - count_tokens(spoken), 0) if reasoning_chars else 0
    estimated = estimated or reasoning > 0
    yield LlmDone(
        units=Units(input_tokens=in_tokens, output_tokens=out_tokens, reasoning_tokens=reasoning),
        ttft_ms=ttft_ms,
        total_ms=int((clock() - start) * MS),
        estimated=estimated,
        empty_due_to_length=length_cut and not spoken,
        handoff_refused=bool(refusal) and handoff is None,
        refusal_reason=refusal,
    )
