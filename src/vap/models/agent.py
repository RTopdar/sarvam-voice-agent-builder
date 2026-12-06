from uuid import UUID

from sqlalchemy import Column, ForeignKey, Index, UniqueConstraint, Uuid, text
from sqlalchemy.types import JSON
from sqlmodel import Field, SQLModel

from vap.core.constants import DEFAULT_MODEL
from vap.models.base import IdTimestamps
from vap.models.enums import TemplateKind


class PromptTemplate(IdTimestamps, table=True):
    __tablename__ = "prompt_template"  # type: ignore

    name: str = Field(unique=True)
    kind: TemplateKind
    body: str
    description: str = ""


class Agent(IdTimestamps, table=True):
    __tablename__ = "agent"  # type: ignore
    __table_args__ = (
        UniqueConstraint("app_id", "slug"),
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
    source_template_id: UUID | None = Field(
        default=None,
        sa_column=Column(Uuid(), ForeignKey("prompt_template.id", ondelete="SET NULL"), nullable=True),
    )
    version: int = 1
    is_active: bool = True


class AgentTool(SQLModel, table=True):
    __tablename__ = "agent_tool"  # type: ignore

    agent_id: UUID = Field(foreign_key="agent.id", primary_key=True)
    tool_id: UUID = Field(foreign_key="tool.id", primary_key=True)
    config_override: dict | None = Field(default=None, sa_column=Column(JSON))
