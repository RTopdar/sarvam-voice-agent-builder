import asyncio
import time
from typing import Any
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessageChunk, HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool
from pydantic import SecretStr
from tests.fakes.chat import ScriptedChat, content, finish, reasoning, tool_calls, usage

from vap.core.config import get_settings
from vap.models.agent import Agent
from vap.runtime.handoff import HANDOFF_CAP_MESSAGE, make_transfer_tool
from vap.runtime.llm_turn import (
    ContentDelta,
    HandoffRequested,
    LlmDone,
    LlmEvent,
    build_agent,
    make_chat_model,
    partial_units,
    stream_llm_turn,
)
from vap.runtime.tools import ToolCtx
from vap.services.prompt_service import count_tokens
from vap.voice.stubs import providers_for

TRANSFER_ARGS = '{"target":"billing","issue_summary":"wrong invoice","announcement":"One moment."}'


def _lookup() -> StructuredTool:
    return StructuredTool.from_function(lambda order_id: "shipped", name="lookup", description="look up")


async def _run(
    script: list[list[Any]], clock: Any = None, tools: list[Any] | None = None
) -> tuple[list[LlmEvent], ScriptedChat]:
    model = ScriptedChat(script=script)
    graph = build_agent(model, tools or [], get_settings())
    stream = stream_llm_turn(graph, [HumanMessage("hi")], clock or time.monotonic)
    return [e async for e in stream], model


def _text(events: list[LlmEvent]) -> str:
    return "".join(e.text for e in events if isinstance(e, ContentDelta))


def _done(events: list[LlmEvent]) -> LlmDone:
    assert isinstance(events[-1], LlmDone)
    return events[-1]


async def test_reasoning_never_in_content_deltas() -> None:
    events, _ = await _run([[reasoning("secret thought"), content("Hello"), content(" there"), usage(10, 20)]])
    assert _text(events) == "Hello there"
    assert "secret" not in repr(events)


async def test_leading_newline_stripped() -> None:
    events, _ = await _run([[content("\n\n"), content("  Hi"), content("\nthere"), usage(1, 1)]])
    assert _text(events) == "Hi\nthere"


async def test_usage_from_trailing_chunk() -> None:
    done = _done((await _run([[content("Hi"), usage(112, 8)]]))[0])
    assert (done.units.input_tokens, done.units.output_tokens, done.units.reasoning_tokens) == (112, 8, 0)
    assert done.estimated is False


async def test_usage_estimated_when_missing() -> None:
    done = _done((await _run([[content("Hello there friend")]]))[0])
    assert done.estimated is True
    assert done.units.output_tokens == count_tokens("Hello there friend")


async def test_reasoning_tokens_estimated_from_output_minus_content() -> None:
    done = _done((await _run([[reasoning("thinking hard"), content("Hi"), usage(10, 50)]]))[0])
    assert done.units.reasoning_tokens == 50 - count_tokens("Hi")
    assert done.units.output_tokens == 50
    assert done.estimated is True


async def test_transfer_emits_handoff_and_no_second_model_call() -> None:
    transfer = make_transfer_tool(["billing"])
    script = [[content("Sure."), tool_calls(("c1", "transfer_to", TRANSFER_ARGS)), usage(5, 5)]]
    events, model = await _run(script, tools=[transfer])
    handoffs = [e for e in events if isinstance(e, HandoffRequested)]
    assert handoffs == [HandoffRequested("billing", "wrong invoice", "One moment.")]
    assert model.calls == 1
    assert isinstance(events[-1], LlmDone)


async def test_transfer_with_other_tool_in_step_ends_turn_before_second_call() -> None:
    transfer = make_transfer_tool(["billing"])
    step = [tool_calls(("c1", "lookup", '{"order_id":"A1"}'), ("c2", "transfer_to", TRANSFER_ARGS)), usage(5, 5)]
    events, model = await _run([step, [content("post transfer reply")]], tools=[transfer, _lookup()])
    assert any(isinstance(e, HandoffRequested) for e in events)
    assert model.calls == 1
    assert "post transfer" not in _text(events)


async def test_ttft_measured_to_first_content_not_reasoning() -> None:
    ticks = iter([0.0, 0.25, 1.0])  # start, first content, end: reasoning chunks must not read the clock
    events, _ = await _run([[reasoning("t"), content("Hi"), usage(1, 1)]], clock=lambda: next(ticks))
    done = _done(events)
    assert (done.ttft_ms, done.total_ms) == (250, 1000)


async def test_empty_content_with_length_flagged() -> None:
    done = _done((await _run([[reasoning("long thought"), finish("length"), usage(5, 300)]]))[0])
    assert done.empty_due_to_length is True
    assert done.ttft_ms is None


def test_partial_units_counts_content_tokens() -> None:
    units = partial_units("Hello there", 40)
    assert (units.input_tokens, units.output_tokens) == (40, count_tokens("Hello there"))


@pytest.mark.parametrize("params", [{}, {"temperature": 0.2, "stream_options": {"include_usage": True}}])
def test_chat_model_kwargs_never_include_stream_options(params: dict[str, Any]) -> None:
    agent = Agent(app_id=uuid4(), name="a", slug="a", description="d", instructions="i", model_params=params)
    model = make_chat_model(agent, SecretStr("k"))
    assert "stream_options" not in model.model_kwargs  # type: ignore[attr-defined]
    assert "stream_options" not in model._default_params  # type: ignore[attr-defined]


def test_sarvam_provider_reuses_one_client_pair_across_turns() -> None:
    settings = get_settings().model_copy(update={"voice_providers": "sarvam", "sarvam_api_key": SecretStr("k")})
    _, _, chat = providers_for(settings)
    agent = Agent(app_id=uuid4(), name="a", slug="a", description="d", instructions="i")
    first, second = chat(agent), chat(agent)
    assert first.client is second.client and first.async_client is second.async_client  # type: ignore[attr-defined]


async def test_off_enum_transfer_is_refused_not_a_handoff() -> None:
    bad = TRANSFER_ARGS.replace("billing", "nonexistent")
    script = [[tool_calls(("c1", "transfer_to", bad)), usage(5, 5)]]
    events, _ = await _run(script, tools=[make_transfer_tool(["billing"])])
    done = _done(events)
    assert not any(isinstance(e, HandoffRequested) for e in events)
    assert done.handoff_refused is True
    assert "Input should be" in done.refusal_reason
    assert "Input should be" not in _text(events)


async def test_cap_refusal_is_flagged_and_not_spoken() -> None:
    ctx = ToolCtx(uuid4(), uuid4(), uuid4(), None, 0, handoff_count=6, handoff_cap=6)  # type: ignore[arg-type]
    tool = make_transfer_tool(["billing"], ctx)
    events, _ = await _run([[tool_calls(("c1", "transfer_to", TRANSFER_ARGS)), usage(5, 5)]], tools=[tool])
    done = _done(events)
    assert done.handoff_refused is True
    assert done.refusal_reason == HANDOFF_CAP_MESSAGE
    assert HANDOFF_CAP_MESSAGE not in _text(events)
    assert not any(isinstance(e, HandoffRequested) for e in events)


async def test_successful_transfer_is_not_flagged_refused() -> None:
    script = [[tool_calls(("c1", "transfer_to", TRANSFER_ARGS)), usage(5, 5)]]
    events, _ = await _run(script, tools=[make_transfer_tool(["billing"])])
    assert _done(events).handoff_refused is False


async def test_tool_loop_sums_usage_and_keeps_text_order() -> None:
    script = [
        [content("Checking. "), tool_calls(("c1", "lookup", '{"order_id":"A1"}')), usage(10, 5)],
        [content("It shipped."), usage(20, 7)],
    ]
    events, _ = await _run(script, tools=[_lookup()])
    done = _done(events)
    assert _text(events) == "Checking. It shipped."
    assert (done.units.input_tokens, done.units.output_tokens) == (30, 12)


async def test_estimated_true_when_usage_missing_but_model_reasoned() -> None:
    done = _done((await _run([[reasoning("hmm"), content("Hi")]]))[0])
    assert done.estimated is True


async def test_list_content_blocks_join_text_only() -> None:
    blocks = AIMessageChunk(
        content=[{"type": "text", "text": "Hi "}, {"type": "tool_use", "id": "x", "name": "n"}, {"type": "text", "text": "you"}]
    )
    events, _ = await _run([[blocks, usage(1, 1)]])
    assert _text(events) == "Hi you"


async def test_transfer_with_missing_args_does_not_raise_or_handoff() -> None:
    tool = StructuredTool.from_function(lambda: "x", name="transfer_to", description="d", return_direct=True)
    events, _ = await _run([[tool_calls(("c1", "transfer_to", "{}")), usage(1, 1)]], tools=[tool])
    assert not any(isinstance(e, HandoffRequested) for e in events)
    assert isinstance(events[-1], LlmDone)


class _Stream:
    def __init__(self, items: list[Any], hang: bool = False) -> None:
        self.items, self.hang, self.closed = items, hang, False

    def __aiter__(self) -> "_Stream":
        return self

    async def __anext__(self) -> Any:
        if self.items:
            return self.items.pop(0)
        if self.hang:
            await asyncio.sleep(10)
        raise StopAsyncIteration

    async def aclose(self) -> None:
        self.closed = True


class _Graph:
    def __init__(self, stream: _Stream) -> None:
        self.stream = stream

    def astream(self, *_: Any, **__: Any) -> _Stream:
        return self.stream


def _msg(text: str) -> tuple[AIMessageChunk, dict[str, Any]]:
    return AIMessageChunk(content=text, id="m1"), {}


async def test_handoff_break_closes_the_stream() -> None:
    call = AIMessageChunk(
        content="", id="m1",
        tool_call_chunks=[{"id": "c1", "name": "transfer_to", "args": TRANSFER_ARGS, "index": 0, "type": "tool_call_chunk"}],
    )  # fmt: skip
    ok = ToolMessage("transferring", tool_call_id="c1", name="transfer_to")
    stream = _Stream([(call, {}), (ok, {}), _msg("never")])
    events = [e async for e in stream_llm_turn(_Graph(stream), [])]  # type: ignore[arg-type]
    assert stream.closed
    assert any(isinstance(e, HandoffRequested) for e in events)
    assert "never" not in _text(events)


async def test_cancel_mid_stream_closes_and_propagates() -> None:
    stream = _Stream([_msg("Hi")], hang=True)

    async def consume() -> None:
        async for _ in stream_llm_turn(_Graph(stream), []):  # type: ignore[arg-type]
            pass

    task = asyncio.create_task(consume())
    await asyncio.sleep(0.05)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert stream.closed


async def test_schema_error_followed_by_speech_is_not_refused() -> None:
    bad = TRANSFER_ARGS.replace("billing", "nonexistent")
    first = [tool_calls(("c1", "transfer_to", bad), ("c2", "lookup", '{"order_id":"A1"}')), usage(5, 5)]
    tools = [make_transfer_tool(["billing"]), _lookup()]
    events, _ = await _run([first, [content("No such team."), usage(8, 4)]], tools=tools)
    done = _done(events)
    assert _text(events) == "No such team."
    assert (done.handoff_refused, done.refusal_reason) == (False, "")
