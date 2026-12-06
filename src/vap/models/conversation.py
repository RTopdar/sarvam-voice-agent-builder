from datetime import datetime
from uuid import UUID

from sqlalchemy import Column, DateTime, UniqueConstraint
from sqlalchemy.types import JSON
from sqlmodel import Field

from vap.models.base import IdTimestamps
from vap.models.enums import Channel, MessageRole, RunStatus, TurnKind


class Conversation(IdTimestamps, table=True):
    __tablename__ = "conversation"  # type: ignore

    user_id: UUID = Field(foreign_key="user.id", index=True)
    app_id: UUID = Field(foreign_key="app.id", index=True)
    entry_agent_id: UUID = Field(foreign_key="agent.id")  # the orchestrator
    active_agent_id: UUID = Field(foreign_key="agent.id")
    caller_ref: str  # user id now, phone number once telephony lands
    channel: Channel
    title: str | None = None
    ended_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    ended_reason: str | None = None
    duration_ms: int | None = None
    handoff_count: int = 0


class AgentRun(IdTimestamps, table=True):
    """One conversation turn; `id` is the turn id."""

    __tablename__ = "agent_run"  # type: ignore
    __table_args__ = (UniqueConstraint("conversation_id", "index"),)

    conversation_id: UUID = Field(foreign_key="conversation.id", index=True, ondelete="CASCADE")
    agent_id: UUID = Field(foreign_key="agent.id")
    index: int
    kind: TurnKind
    interrupted: bool = False
    status: RunStatus = RunStatus.running
    langfuse_trace_id: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    eos_ms: int | None = None
    stt_ms: int | None = None
    llm_ttft_ms: int | None = None
    tts_ttfb_ms: int | None = None
    gap_ms: int | None = None
    greet_ms: int | None = None  # greeting turn only
    error: str | None = None


class Message(IdTimestamps, table=True):
    """Final text only (user or assistant); partials and caller audio are never stored."""

    __tablename__ = "message"  # type: ignore

    conversation_id: UUID = Field(foreign_key="conversation.id", index=True, ondelete="CASCADE")
    run_id: UUID | None = Field(default=None, foreign_key="agent_run.id")
    agent_id: UUID | None = Field(default=None, foreign_key="agent.id")
    role: MessageRole
    content: str
    interrupted: bool = False
    language: str | None = None
    tool_calls: dict | None = Field(default=None, sa_column=Column(JSON))
    input_tokens: int | None = None
    output_tokens: int | None = None
    reasoning_tokens: int | None = None
