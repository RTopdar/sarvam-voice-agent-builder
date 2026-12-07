"""Response shapes for conversation history, used by the admin views and the caller's own history."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from vap.models.enums import MessageRole, TurnKind
from vap.runtime.events import TurnLatency, UsageItem
from vap.schemas.base import StrictModel


class ConversationSummary(StrictModel):
    """One conversation in a list. cost_inr is null when any usage line has no price, so the total is
    unknown."""
    id: UUID
    app_id: UUID
    app_name: str
    user_id: UUID
    started_at: datetime
    ended_at: datetime | None
    ended_reason: str | None
    duration_ms: int | None
    turns: int
    interrupted_turns: int
    handoff_count: int
    cost_inr: Decimal | None  # None when any usage row is unpriced
    price_known: bool


class MessageRead(StrictModel):
    """One stored message. Only final text is kept; partial speech is never stored."""
    id: UUID
    run_id: UUID | None
    role: MessageRole
    agent_id: UUID | None
    agent_name: str | None
    text: str
    interrupted: bool
    input_tokens: int | None
    output_tokens: int | None
    reasoning_tokens: int | None
    created_at: datetime


class TurnRead(StrictModel):
    """One turn with its latency, usage lines and cost."""
    id: UUID
    index: int
    kind: TurnKind
    interrupted: bool
    latency: TurnLatency
    usage: list[UsageItem]
    cost_inr: Decimal | None


class HandoffRead(StrictModel):
    """One handoff between two agents, with the summary given and the announcement made."""
    run_id: UUID
    from_agent: str
    to_agent: str
    issue_summary: str
    announcement: str
    confirmed: bool | None


class ToolCallRead(StrictModel):
    """No args or result: tool payloads can hold caller data."""

    run_id: UUID
    agent_id: UUID
    tool: str
    status: str
    duration_ms: int
    cached_hit: bool


class ConversationDetail(StrictModel):
    """Full history of one conversation: summary, messages, turns, handoffs and tool calls."""
    summary: ConversationSummary
    messages: list[MessageRead]
    turns: list[TurnRead]
    handoffs: list[HandoffRead]
    tool_calls: list[ToolCallRead]
