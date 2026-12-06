from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from vap.models import Agent, App, Message
from vap.models.enums import MessageRole
from vap.services.prompt_service import compose_static_layers, count_tokens

GREETING_CUE = (
    "The call has just connected. Greet the caller by name if known, in their preferred language, "
    "in one short sentence, and ask how you can help."
)
CALLER_MARKER = "Caller context:"


@dataclass(frozen=True)
class CallerContext:
    user_id: UUID
    name: str | None
    language: str


@dataclass(frozen=True)
class HandoffBriefing:
    from_agent_name: str
    issue_summary: str
    recent_lines: list[str]


@dataclass(frozen=True)
class PromptParts:
    text: str
    static_tokens: int
    caller_tokens: int
    briefing_tokens: int


def _roster(agents: Sequence[Agent], current: Agent) -> str:
    lines = [
        f"- {a.name} (slug {a.slug}): {(a.description.strip().splitlines() or [''])[0]}"
        for a in agents
        if a.is_active and not a.is_orchestrator and a.id != current.id
    ]
    if not lines:
        return ""
    return "Departments you can transfer to with `transfer_to` (use the slug):\n" + "\n".join(lines)


def _caller_text(caller: CallerContext) -> str:
    name = caller.name or "name unknown"
    return f"{CALLER_MARKER}\nThe caller's name: {name}. Preferred language: {caller.language}."


def _briefing_text(b: HandoffBriefing) -> str:
    recent = "\n".join(b.recent_lines)
    return (
        f"Handoff briefing from {b.from_agent_name}:\n{b.issue_summary}\n"
        f"Recent conversation:\n{recent}\n"
        'Open by confirming this with the caller ("As per the info I received ... am I correct?").'
    )


def build_system_prompt(
    app: App,
    agent: Agent,
    caller: CallerContext,
    briefing: HandoffBriefing | None,
    roster: Sequence[Agent] = (),
) -> PromptParts:
    """Order: platform, app, agent (+ roster for the orchestrator), tone, caller, briefing."""
    # the roster is per-app, so the static prefix stays identical across callers
    instructions = agent.instructions
    if agent.is_orchestrator and (listing := _roster(roster, agent)):
        instructions = f"{instructions}\n\n{listing}"
    static = "\n\n".join(
        la.text for la in compose_static_layers(app.general_instruction, instructions, agent.tone)
    )
    caller_text = _caller_text(caller)
    briefing_text = _briefing_text(briefing) if briefing else ""
    text = "\n\n".join(t for t in (static, caller_text, briefing_text) if t)
    caller_tokens = count_tokens(caller_text)
    briefing_tokens = count_tokens(briefing_text) if briefing_text else 0
    # BPE is not additive across joins, so the static share is the remainder
    return PromptParts(
        text, count_tokens(text) - caller_tokens - briefing_tokens, caller_tokens, briefing_tokens
    )


def history_messages(messages: Sequence[Message], window: int) -> list[BaseMessage]:
    spoken = [
        m for m in messages if m.role in (MessageRole.user, MessageRole.assistant) and not m.interrupted
    ]
    return [(HumanMessage if m.role == MessageRole.user else AIMessage)(m.content) for m in spoken[-window:]]
