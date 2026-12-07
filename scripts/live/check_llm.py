"""One real turn and one forced transfer_to via build_agent + stream_llm_turn. VAP_LIVE=1, cap 3 calls."""

# ruff: noqa: S101

import asyncio
import sys
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import SecretStr

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # run as a plain script
from scripts.live._guard import SpendGuard, require_live  # noqa: E402

from vap.core.config import Settings  # noqa: E402
from vap.models.agent import Agent  # noqa: E402
from vap.runtime.handoff import make_transfer_tool  # noqa: E402
from vap.runtime.llm_turn import (  # noqa: E402
    ContentDelta,
    HandoffRequested,
    LlmDone,
    build_agent,
    make_chat_model,
    stream_llm_turn,
)

SYSTEM = "You are a front desk agent. Be brief. When asked to transfer, call transfer_to alone."


async def main() -> None:
    """Two real model passes: a plain reply, then a forced transfer_to that must produce one handoff."""
    key = require_live("check_llm")
    guard = SpendGuard(Decimal("1"), max_audio_s=0, max_tts_chars=0, max_llm_calls=3)
    agent = Agent(app_id=uuid4(), name="a", slug="a", description="d", instructions="i")
    model = make_chat_model(agent, SecretStr(key))

    guard.charge_llm()
    graph = build_agent(model, [], Settings())  # no tools: a plain reply
    hello = [SystemMessage(SYSTEM), HumanMessage("Say hello in one sentence.")]
    events = [e async for e in stream_llm_turn(graph, hello)]
    text = "".join(e.text for e in events if isinstance(e, ContentDelta))
    done = events[-1]
    assert isinstance(done, LlmDone)
    assert text.strip(), "no content deltas"
    assert done.units.input_tokens > 0 and done.units.output_tokens > 0, "usage missing"
    print(f"turn: {text!r} units={done.units} ttft_ms={done.ttft_ms} estimated={done.estimated}")

    guard.charge_llm()
    # the transfer tool alone, as the runner offers it (D-LLM-3: a lone transfer is one model call)
    graph = build_agent(model, [make_transfer_tool(["billing"])], Settings())
    ask = "My invoice is wrong. Transfer me to billing now with transfer_to."
    events = [e async for e in stream_llm_turn(graph, [SystemMessage(SYSTEM), HumanMessage(ask)])]
    handoffs = [e for e in events if isinstance(e, HandoffRequested)]
    assert len(handoffs) == 1, f"expected one handoff, got {events}"
    h = handoffs[0]
    assert h.target == "billing" and h.issue_summary and h.announcement, h
    print(f"handoff: {h} spent_inr={guard.spent_inr}")
    print("PASS check_llm")


asyncio.run(main())
