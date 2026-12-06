from typing import Any
from uuid import uuid4

import pytest
from langchain_core.messages import HumanMessage
from langchain_core.tools import StructuredTool
from pydantic import SecretStr
from tests.fakes.chat import ScriptedChat, content, finish, reasoning, tool_calls, usage

from vap.core.config import Settings
from vap.models.agent import Agent
from vap.runtime.handoff import make_transfer_tool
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
from vap.services.prompt_service import count_tokens

TRANSFER_ARGS = '{"target":"billing","issue_summary":"wrong invoice","announcement":"One moment."}'


def _lookup() -> StructuredTool:
    return StructuredTool.from_function(lambda order_id: "shipped", name="lookup", description="look up")


async def _run(
    script: list[list[Any]], clock: Any = None, tools: list[Any] | None = None
) -> tuple[list[LlmEvent], ScriptedChat]:
    model = ScriptedChat(script=script)
    graph = build_agent(model, tools or [], Settings())
    args = (graph, [HumanMessage("hi")]) if clock is None else (graph, [HumanMessage("hi")], clock)
    return [e async for e in stream_llm_turn(*args)], model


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
