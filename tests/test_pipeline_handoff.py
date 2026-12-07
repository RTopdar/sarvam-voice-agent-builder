from uuid import uuid4

import pytest
from langchain_core.messages import SystemMessage
from sqlmodel import col, select
from tests.fakes.chat import content, tool_calls, usage
from tests.fakes.pipeline import TRANSFER_ARGS, caller_input, make_rig

from vap.core.config import get_settings
from vap.models import Conversation, HandoffEvent, UsageEvent
from vap.models.enums import Stage
from vap.runtime.events import HandoffEv, TurnDone
from vap.runtime.tracing import CallTracer
from vap.services.runtime_prompt import CallerContext

TRANSFER = [[tool_calls(("c1", "transfer_to", TRANSFER_ARGS)), usage(20, 5)]]
CONFIRM = [[content("As per the info I received, you want a refund, am I correct?"), usage(30, 10)]]


async def test_handoff_announcement_in_outgoing_speaker_then_incoming_speaker(session_factory) -> None:
    rig = await make_rig(session_factory, TRANSFER, CONFIRM)
    out = await rig.run(rig.state(), caller_input())
    assert [s for s, _ in rig.tts_made[0].spoken] == ["voiceA", "voiceB"]
    assert rig.tts_made[0].spoken[0][1] == "One moment, connecting you."
    ev = next(e for e in out if isinstance(e, HandoffEv))
    assert (ev.from_agent.id, ev.to_agent.id) == (rig.orch.id, rig.billing.id)
    assert out.index(ev) < next(i for i, e in enumerate(out) if isinstance(e, bytes))
    assert isinstance(out[-1], TurnDone)


async def test_handoff_persisted_and_active_agent_switched(session_factory) -> None:
    rig = await make_rig(session_factory, TRANSFER, CONFIRM)
    state = rig.state()
    await rig.run(state, caller_input())
    assert (state.active_agent_id, state.handoff_count) == (rig.billing.id, 1)
    async with session_factory() as s:
        row = (await s.execute(select(HandoffEvent))).scalar_one()
        conv = (await s.execute(select(Conversation))).scalar_one()
    assert (row.from_agent_id, row.to_agent_id) == (rig.orch.id, rig.billing.id)
    assert row.issue_summary == "refund for order 77" and row.confirmed is True
    assert (conv.active_agent_id, conv.handoff_count) == (rig.billing.id, 1)


async def test_incoming_agent_has_no_transfer_tool_same_turn(session_factory) -> None:
    rig = await make_rig(session_factory, TRANSFER, CONFIRM)
    await rig.run(rig.state(), caller_input())
    assert ["transfer_to"] in rig.chats["front"].bound
    assert all("transfer_to" not in names for names in rig.chats["billing"].bound)
    assert rig.chats["billing"].calls == 1


async def test_handoff_cap_per_conversation_removes_transfer_tool(session_factory) -> None:
    rig = await make_rig(session_factory, CONFIRM, CONFIRM)
    state = rig.state()
    state.handoff_count = get_settings().max_handoffs_per_conversation
    await rig.run(state, caller_input())
    assert all("transfer_to" not in names for names in rig.chats["front"].bound)


async def test_incoming_briefing_contains_issue_summary(session_factory) -> None:
    rig = await make_rig(session_factory, TRANSFER, CONFIRM)
    await rig.run(rig.state(), caller_input("my refund has not arrived"))
    system = next(m for m in rig.chats["billing"].seen[0] if isinstance(m, SystemMessage))
    assert "refund for order 77" in str(system.content) and "my refund has not arrived" in str(system.content)


@pytest.mark.parametrize(("reply", "confirmed"), [("Sure, I can help.", False), ("Is that right?", True)])
async def test_missing_confirmation_marks_unconfirmed(session_factory, reply: str, confirmed: bool) -> None:
    rig = await make_rig(session_factory, TRANSFER, [[content(reply), usage(30, 10)]])
    await rig.run(rig.state(), caller_input())
    async with session_factory() as s:
        row = (await s.execute(select(HandoffEvent))).scalar_one()
    assert row.confirmed is confirmed


async def test_handoff_turn_records_two_llm_usage_rows(session_factory) -> None:
    rig = await make_rig(session_factory, TRANSFER, CONFIRM)
    await rig.run(rig.state(), caller_input())
    async with session_factory() as s:
        rows = (await s.execute(select(UsageEvent).where(col(UsageEvent.stage) == Stage.llm))).scalars().all()
    assert {r.agent_id for r in rows} == {rig.orch.id, rig.billing.id} and len(rows) == 2


@pytest.mark.parametrize("name", ["Jo", "Al"])
def test_short_caller_name_redacted_on_word_boundary(name: str) -> None:
    tracer = CallTracer(None, uuid4(), CallerContext(uuid4(), name, "en-IN"))
    assert tracer.redact(f"hi {name.lower()}, ok? {name}son stays") == f"hi [caller], ok? {name}son stays"


@pytest.mark.parametrize(
    ("language", "text"),
    [
        ("hi-IN", "मेरा नाम आशा है"),
        ("bn-IN", "আমার নাম আশা"),
        ("hi-IN", "mera naam Aasha hai"),  # romanised spellings escape the name pattern too
        ("unknown", "my name is Aasha"),
        ("en-IN", "my name is आशा"),  # an English call where speech recognition wrote native script
    ],
)
def test_no_text_is_traced_when_the_name_cannot_be_redacted(language: str, text: str) -> None:
    tracer = CallTracer(None, uuid4(), CallerContext(uuid4(), "Asha", language))
    assert tracer.redact_any({"caller": text, "history_messages": 2}) == {
        "caller": f"[{len(text)} chars]", "history_messages": 2,
    }  # fmt: skip


def test_english_text_with_punctuation_and_symbols_is_still_traced() -> None:
    tracer = CallTracer(None, uuid4(), CallerContext(uuid4(), "Asha", "en-IN"))
    assert tracer.redact("Asha’s café bill is ₹20 – ok…") == "[caller]’s café bill is ₹20 – ok…"
