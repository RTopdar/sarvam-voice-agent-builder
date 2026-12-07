"""Ledger tables: one row per billable provider call (UsageEvent), per handoff between agents
(HandoffEvent) and per tool invocation (ToolCall)."""

from decimal import Decimal
from uuid import UUID

from sqlalchemy import Column, Enum, Numeric, UniqueConstraint
from sqlalchemy.types import JSON
from sqlmodel import Field

from vap.models.base import IdTimestamps
from vap.models.enums import Stage


class HandoffEvent(IdTimestamps, table=True):
    """One handoff from one agent to another, with the summary and the announcement the caller heard."""
    __tablename__ = "handoff_event"  # type: ignore

    conversation_id: UUID = Field(foreign_key="conversation.id", index=True, ondelete="CASCADE")
    run_id: UUID = Field(foreign_key="agent_run.id")
    from_agent_id: UUID = Field(foreign_key="agent.id")
    to_agent_id: UUID = Field(foreign_key="agent.id")
    issue_summary: str
    announcement: str
    confirmed: bool | None = None


class UsageEvent(IdTimestamps, table=True):
    """One billable provider call. `stage` is stt, llm or tts (checked in ledger_service)."""

    __tablename__ = "usage_event"  # type: ignore

    conversation_id: UUID = Field(foreign_key="conversation.id", index=True, ondelete="CASCADE")
    run_id: UUID = Field(foreign_key="agent_run.id", index=True)
    agent_id: UUID | None = Field(default=None, foreign_key="agent.id")
    stage: Stage = Field(sa_column=Column(Enum(Stage, name="latency_stage"), nullable=False))
    model_id: str
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    reasoning_tokens: int = 0
    audio_ms: int = 0
    chars: int = 0
    latency_ms: int | None = None
    ttft_ms: int | None = None
    price_ids: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    # None when no price row covered this event; that is unknown, never treated as zero
    cost_inr: Decimal | None = Field(default=None, sa_type=Numeric(18, 8))
    estimated: bool = False
    request_id: str | None = None
    langfuse_trace_id: str | None = None


class ToolCall(IdTimestamps, table=True):
    """One tool invocation in a turn. Only a hash of the arguments is stored. The unique
    (conversation, idempotency_key) pair stops the same call being recorded twice.
    """
    __tablename__ = "tool_call"  # type: ignore
    __table_args__ = (UniqueConstraint("conversation_id", "idempotency_key"),)

    conversation_id: UUID = Field(foreign_key="conversation.id", index=True, ondelete="CASCADE")
    run_id: UUID = Field(foreign_key="agent_run.id")
    agent_id: UUID = Field(foreign_key="agent.id")
    tool: str
    args_hash: str
    idempotency_key: str
    status: str
    result: dict | None = Field(default=None, sa_column=Column(JSON))
    duration_ms: int
    cached_hit: bool = False
