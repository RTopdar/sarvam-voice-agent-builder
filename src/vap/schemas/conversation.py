from datetime import datetime
from decimal import Decimal
from uuid import UUID

from vap.models.enums import MessageRole, TurnKind
from vap.runtime.events import TurnLatency, UsageItem
from vap.schemas.base import StrictModel


class ConversationSummary(StrictModel):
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
    id: UUID
    index: int
    kind: TurnKind
    interrupted: bool
    latency: TurnLatency
    usage: list[UsageItem]
    cost_inr: Decimal | None


class HandoffRead(StrictModel):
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
    summary: ConversationSummary
    messages: list[MessageRead]
    turns: list[TurnRead]
    handoffs: list[HandoffRead]
    tool_calls: list[ToolCallRead]
