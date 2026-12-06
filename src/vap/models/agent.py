from uuid import UUID

from sqlalchemy import CheckConstraint, Column, UniqueConstraint
from sqlalchemy.types import JSON
from sqlmodel import Field, SQLModel

from vap.models.base import IdTimestamps
from vap.models.enums import CitationMode, LinkType


class Agent(IdTimestamps, table=True):
    __tablename__ = "agent"  # type: ignore
    __table_args__ = (UniqueConstraint("owner_id", "slug"),)

    owner_id: UUID = Field(foreign_key="user.id", index=True)
    name: str
    slug: str
    description: str
    system_prompt: str
    model_provider: str
    model_name: str
    model_params: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    citation_mode: CitationMode = CitationMode.required
    max_delegation_depth: int = 3
    voice_config: dict | None = Field(default=None, sa_column=Column(JSON))
    is_active: bool = True
    version: int = 1


class AgentLink(IdTimestamps, table=True):
    __tablename__ = "agent_link"  # type: ignore
    __table_args__ = (
        UniqueConstraint("source_agent_id", "target_agent_id"),
        CheckConstraint("source_agent_id <> target_agent_id"),
    )

    source_agent_id: UUID = Field(foreign_key="agent.id", index=True)
    target_agent_id: UUID = Field(foreign_key="agent.id", index=True)
    link_type: LinkType = LinkType.delegate
    tool_name_override: str | None = None
    instructions: str | None = None
    is_active: bool = True


class AgentTool(SQLModel, table=True):
    __tablename__ = "agent_tool"  # type: ignore

    agent_id: UUID = Field(foreign_key="agent.id", primary_key=True)
    tool_id: UUID = Field(foreign_key="tool.id", primary_key=True)
    config_override: dict | None = Field(default=None, sa_column=Column(JSON))
