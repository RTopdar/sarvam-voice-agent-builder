from datetime import datetime
from uuid import UUID

from sqlalchemy import Column, DateTime
from sqlalchemy.types import JSON
from sqlmodel import Field

from vap.models.base import IdTimestamps
from vap.models.enums import Channel, MessageRole, RunStatus


class Conversation(IdTimestamps, table=True):
    __tablename__ = "conversation"  # type: ignore

    user_id: UUID = Field(foreign_key="user.id", index=True)
    entry_agent_id: UUID = Field(foreign_key="agent.id")
    channel: Channel
    title: str | None = None
    ended_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


class AgentRun(IdTimestamps, table=True):
    __tablename__ = "agent_run"  # type: ignore

    conversation_id: UUID = Field(foreign_key="conversation.id", index=True, ondelete="CASCADE")
    agent_id: UUID = Field(foreign_key="agent.id")
    parent_run_id: UUID | None = Field(default=None, foreign_key="agent_run.id")
    depth: int = 0
    status: RunStatus = RunStatus.running
    langfuse_trace_id: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    error: str | None = None


class Message(IdTimestamps, table=True):
    __tablename__ = "message"  # type: ignore

    conversation_id: UUID = Field(foreign_key="conversation.id", index=True, ondelete="CASCADE")
    run_id: UUID | None = Field(default=None, foreign_key="agent_run.id")
    role: MessageRole
    content: str
    tool_calls: dict | None = Field(default=None, sa_column=Column(JSON))
    audio_ref: str | None = None
