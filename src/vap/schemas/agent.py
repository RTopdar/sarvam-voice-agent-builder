"""Request and response shapes for agents. Bodies are validated here before the service layer sees them."""

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from pydantic import ConfigDict, Field, Strict, model_validator

from vap.core.constants import DEFAULT_MODEL
from vap.core.sarvam_langs import SupportedLanguage
from vap.schemas.base import StrictModel
from vap.schemas.sarvam_config import ModelParams, VoiceConfig

AgentName = Annotated[str, Field(min_length=1, max_length=100)]
AgentSlug = Annotated[str, Field(pattern=r"^[a-z0-9-]{2,40}$")]
Description = Annotated[str, Field(max_length=500)]
Instructions = Annotated[str, Field(max_length=20_000)]
Tone = Annotated[str, Field(max_length=2_000)]


Languages = list[SupportedLanguage]
LanguageList = Annotated[Languages, Field(min_length=1)]
# JSON sends ids as strings; lax mode lets pydantic parse them into UUIDs
TemplateId = Annotated[UUID, Strict(False)]


def _default_voice() -> VoiceConfig:
    return VoiceConfig(model="bulbul:v4-flash", speaker="simran_en_customer")


class AgentCreate(StrictModel):
    """Create an agent. Give instructions and tone directly, or a template id to copy its text.
    Only one agent per app can be the orchestrator.
    """
    name: AgentName
    slug: AgentSlug
    description: Description = ""
    instructions: Instructions = ""
    tone: Tone = ""
    languages: LanguageList = ["en-IN"]  # noqa: RUF012 - pydantic copies defaults
    voice: VoiceConfig = Field(default_factory=_default_voice)
    model_name: str = Field(default=DEFAULT_MODEL, min_length=1, max_length=100)
    model_params: ModelParams = Field(default_factory=ModelParams)
    is_orchestrator: bool = False
    instructions_template_id: TemplateId | None = None
    tone_template_id: TemplateId | None = None


class AgentUpdate(StrictModel):
    """Partial agent update. Send at least one field. Changing instructions, tone, model or voice
    creates a new version number.
    """
    name: AgentName | None = None
    description: Description | None = None
    instructions: Instructions | None = None
    tone: Tone | None = None
    languages: LanguageList | None = None
    voice: VoiceConfig | None = None
    model_name: str | None = Field(default=None, min_length=1, max_length=100)
    model_params: ModelParams | None = None

    @model_validator(mode="after")
    def _not_empty(self) -> "AgentUpdate":
        if not self.model_fields_set:
            raise ValueError("no fields to update")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("fields cannot be null")
        return self


class OrchestratorSwitch(StrictModel):
    """Name the active agent of the app that should become its orchestrator."""
    agent_id: TemplateId


class AgentRead(StrictModel):
    """An agent as the API returns it, including its version number."""
    model_config = ConfigDict(from_attributes=True, strict=False)

    id: UUID
    app_id: UUID
    name: str
    slug: str
    description: str
    instructions: str
    tone: str
    languages: list[str]
    voice: dict[str, Any]
    model_name: str
    model_params: dict[str, Any]
    is_orchestrator: bool
    source_template_id: UUID | None
    version: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
