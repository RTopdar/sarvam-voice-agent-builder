"""Request and response shapes for prompt templates."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import ConfigDict, Field, Strict, model_validator

from vap.models.enums import TemplateKind
from vap.schemas.base import StrictModel

TemplateName = Annotated[str, Field(min_length=1, max_length=100)]
TemplateBody = Annotated[str, Field(min_length=1, max_length=20000)]


class TemplateCreate(StrictModel):
    """Create a reusable instruction or tone template. Names must be unique."""
    name: TemplateName
    kind: Annotated[TemplateKind, Strict(False)]
    body: TemplateBody
    description: str = ""


class TemplateUpdate(StrictModel):
    """Partial template update. Send at least one field; null is not accepted for any field."""
    name: TemplateName | None = None
    kind: Annotated[TemplateKind, Strict(False)] | None = None
    body: TemplateBody | None = None
    description: str | None = None

    @model_validator(mode="after")
    def _not_empty(self) -> "TemplateUpdate":
        if not self.model_fields_set:
            raise ValueError("no fields to update")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("fields cannot be null")
        return self


class TemplateRead(StrictModel):
    """A template as the API returns it."""
    model_config = ConfigDict(from_attributes=True, strict=False)

    id: UUID
    name: str
    kind: TemplateKind
    body: str
    description: str
    created_at: datetime
    updated_at: datetime
