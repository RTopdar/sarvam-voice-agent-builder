"""Agents and prompt templates. An app has several agents; one of them, the orchestrator, answers
first and hands the call to the others."""

from uuid import UUID

from sqlalchemy import Column, ForeignKey, Index, UniqueConstraint, Uuid, text
from sqlalchemy.types import JSON
from sqlmodel import Field, SQLModel

from vap.core.constants import DEFAULT_MODEL
from vap.models.base import IdTimestamps
from vap.models.enums import TemplateKind


class PromptTemplate(IdTimestamps, table=True):
    """Reusable instruction or tone text an admin can copy into agents. Copies are taken when an agent
    is created; later edits to the template do not change existing agents.
    """
    __tablename__ = "prompt_template"  # type: ignore

    name: str = Field(unique=True)
    kind: TemplateKind
    body: str
    description: str = ""


class Agent(IdTimestamps, table=True):
    """One voice agent inside an app: instructions, tone, languages, voice and model settings.
    Changing instructions, tone, model, languages, model params or voice bumps version.
    """
    __tablename__ = "agent"  # type: ignore
    __table_args__ = (
        UniqueConstraint("app_id", "slug"),
        # partial unique index: at most one active orchestrator per app
        Index(
            "uq_agent_one_active_orchestrator",
            "app_id",
            unique=True,
            postgresql_where=text("is_orchestrator AND is_active"),
            sqlite_where=text("is_orchestrator AND is_active"),
        ),
    )

    app_id: UUID = Field(foreign_key="app.id", index=True)
    name: str
    slug: str
    description: str
    instructions: str
    tone: str = ""
    languages: list[str] = Field(default_factory=lambda: ["en-IN"], sa_column=Column(JSON, nullable=False))
    voice: dict = Field(
        default_factory=lambda: {"model": "bulbul:v4-flash", "speaker": "simran_en_customer"},
        sa_column=Column(JSON, nullable=False),
    )
    model_name: str = DEFAULT_MODEL
    model_params: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    is_orchestrator: bool = False
    # the template the instructions were copied from; cleared if that template is deleted
    source_template_id: UUID | None = Field(
        default=None,
        sa_column=Column(Uuid(), ForeignKey("prompt_template.id", ondelete="SET NULL"), nullable=True),
    )
    # bumped on each change to a versioned field
    version: int = 1
    is_active: bool = True


class AgentTool(SQLModel, table=True):
    """Links an agent to a tool, with optional per-agent overrides of the tool's config."""
    __tablename__ = "agent_tool"  # type: ignore

    agent_id: UUID = Field(foreign_key="agent.id", primary_key=True)
    tool_id: UUID = Field(foreign_key="tool.id", primary_key=True)
    config_override: dict | None = Field(default=None, sa_column=Column(JSON))
