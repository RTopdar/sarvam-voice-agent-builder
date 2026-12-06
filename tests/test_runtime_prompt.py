from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage

from vap.models import Agent, App, Message
from vap.models.enums import MessageRole
from vap.services.prompt_service import count_tokens
from vap.services.runtime_prompt import (
    CallerContext,
    HandoffBriefing,
    build_system_prompt,
    history_messages,
)

APP = App(name="Acme", slug="acme", general_instruction="APP-RULES")
AGENT = Agent(
    app_id=uuid4(), name="Billing", slug="billing", description="d", instructions="AGENT-INSTR", tone="TONE-X"
)
ORCH = Agent(
    app_id=uuid4(),
    name="Front",
    slug="front",
    description="d",
    instructions="ORCH-INSTR",
    is_orchestrator=True,
)
ALICE = CallerContext(user_id=uuid4(), name="Alice", language="hi-IN")
BRIEF = HandoffBriefing("Front", "wants refund for order 12", ["caller: refund please"])


def _msg(role: MessageRole, content: str, interrupted: bool = False) -> Message:
    return Message(conversation_id=uuid4(), role=role, content=content, interrupted=interrupted)


def test_system_prompt_layer_order() -> None:
    text = build_system_prompt(APP, AGENT, ALICE, BRIEF).text
    marks = ["Platform rules", "APP-RULES", "AGENT-INSTR", "TONE-X", "Alice", "wants refund"]
    positions = [text.index(m) for m in marks]
    assert positions == sorted(positions)


def test_static_prefix_identical_across_callers() -> None:
    bob = CallerContext(user_id=uuid4(), name="Bob", language="en-IN")
    a = build_system_prompt(APP, AGENT, ALICE, None)
    b = build_system_prompt(APP, AGENT, bob, None)
    marker = "Caller context:"
    assert a.text.split(marker)[0] == b.text.split(marker)[0]
    assert a.static_tokens == b.static_tokens


def test_briefing_present_only_when_given() -> None:
    assert "wants refund" not in build_system_prompt(APP, AGENT, ALICE, None).text
    with_brief = build_system_prompt(APP, AGENT, ALICE, BRIEF)
    assert "wants refund" in with_brief.text
    assert "am I correct" in with_brief.text
    assert with_brief.briefing_tokens > 0


def test_caller_without_name_marked_unknown() -> None:
    anon = CallerContext(user_id=uuid4(), name=None, language="en-IN")
    assert "name unknown" in build_system_prompt(APP, AGENT, anon, None).text


def test_history_window_keeps_last_n() -> None:
    msgs = [_msg(MessageRole.user if i % 2 == 0 else MessageRole.assistant, f"m{i}") for i in range(6)]
    out = history_messages(msgs, 3)
    assert [m.content for m in out] == ["m3", "m4", "m5"]
    assert isinstance(out[0], AIMessage)
    assert isinstance(out[1], HumanMessage)


def test_history_excludes_partial_and_system() -> None:
    msgs = [
        _msg(MessageRole.system, "sys"),
        _msg(MessageRole.user, "hi"),
        _msg(MessageRole.assistant, "partial", interrupted=True),
        _msg(MessageRole.tool, "t"),
        _msg(MessageRole.assistant, "ok"),
    ]
    assert [m.content for m in history_messages(msgs, 10)] == ["hi", "ok"]


def test_token_split_sums_to_count_of_text() -> None:
    p = build_system_prompt(APP, AGENT, ALICE, BRIEF)
    assert p.static_tokens + p.caller_tokens + p.briefing_tokens == count_tokens(p.text)


def test_roster_lists_all_active_departments_including_new_agent() -> None:
    bangla = Agent(
        app_id=uuid4(),
        name="Bangla Support",
        slug="bangla-support",
        description="Helps in Bengali.\nMore.",
        instructions="x",
    )
    off = Agent(app_id=uuid4(), name="Old", slug="old", description="gone", instructions="x", is_active=False)
    text = build_system_prompt(APP, ORCH, ALICE, None, roster=[AGENT, bangla, off, ORCH]).text
    assert "bangla-support" in text
    assert "Helps in Bengali." in text
    assert "More." not in text
    assert "billing" in text
    assert "slug old" not in text
    assert "- Front" not in text


def test_roster_only_for_orchestrator() -> None:
    assert "billing" not in build_system_prompt(APP, AGENT, ALICE, None, roster=[AGENT]).text
