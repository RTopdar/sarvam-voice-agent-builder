"""Request and response shapes for apps."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import ConfigDict, Field, model_validator

from vap.core.sarvam_langs import SupportedLanguage
from vap.schemas.base import StrictModel

AppName = Annotated[str, Field(min_length=1, max_length=100)]
AppSlug = Annotated[str, Field(pattern=r"^[a-z0-9-]{2,40}$")]
GeneralInstruction = Annotated[str, Field(max_length=10_000)]
LanguageCode = SupportedLanguage
HistoryWindow = Annotated[int, Field(ge=2, le=100)]


class AppCreate(StrictModel):
    """Create an app. The slug appears in URLs: 2 to 40 characters of lowercase letters, digits and
    hyphens."""
    name: AppName
    slug: AppSlug
    general_instruction: GeneralInstruction = ""
    default_language: LanguageCode = "en-IN"
    history_window: HistoryWindow = 20


class AppUpdate(StrictModel):
    """Partial app update. Send at least one field; null is not accepted for any field."""
    name: AppName | None = None
    general_instruction: GeneralInstruction | None = None
    default_language: LanguageCode | None = None
    history_window: HistoryWindow | None = None

    @model_validator(mode="after")
    def _not_empty(self) -> "AppUpdate":
        if not self.model_fields_set:
            raise ValueError("no fields to update")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("fields cannot be null")
        return self


class AppRead(StrictModel):
    """An app as the API returns it. ready is true when calls can start (it has an active orchestrator)."""
    model_config = ConfigDict(from_attributes=True, strict=False)

    id: UUID
    name: str
    slug: str
    general_instruction: str
    default_language: str
    orchestrator_agent_id: UUID | None
    history_window: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    agent_count: int
    ready: bool
