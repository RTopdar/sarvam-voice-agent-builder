from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import ConfigDict, Field, Strict, model_validator

from vap.models.enums import PriceUnit
from vap.schemas.base import StrictModel

PlanTier = Literal["pay_as_you_go", "pro", "growth", "business"]
ModelId = Annotated[str, Field(min_length=1, max_length=100)]
InrPerUnit = Annotated[Decimal, Strict(False), Field(ge=0, le=1000, decimal_places=8)]
Day = Annotated[date, Strict(False)]
OptionalDay = Annotated[date | None, Strict(False)]


class PriceCreate(StrictModel):
    model_id: ModelId
    unit: Annotated[PriceUnit, Strict(False)]
    plan_tier: PlanTier
    inr_per_unit: InrPerUnit
    effective_from: Day
    effective_to: OptionalDay = None
    source_note: str = ""

    @model_validator(mode="after")
    def _window_ordered(self) -> "PriceCreate":
        if self.effective_to is not None and self.effective_to < self.effective_from:
            raise ValueError("effective_to must be on or after effective_from")
        return self


class PriceUpdate(StrictModel):
    inr_per_unit: InrPerUnit | None = None
    effective_to: OptionalDay = None
    source_note: str | None = None

    @model_validator(mode="after")
    def _not_empty(self) -> "PriceUpdate":
        if not self.model_fields_set:
            raise ValueError("no fields to update")
        if self.inr_per_unit is None and "inr_per_unit" in self.model_fields_set:
            raise ValueError("inr_per_unit cannot be null")
        if self.source_note is None and "source_note" in self.model_fields_set:
            raise ValueError("source_note cannot be null")
        return self


class PriceRead(StrictModel):
    model_config = ConfigDict(from_attributes=True, strict=False)

    id: Annotated[UUID, Strict(False)]
    model_id: str
    unit: PriceUnit
    plan_tier: str
    inr_per_unit: Annotated[Decimal, Strict(False)]
    effective_from: Day
    effective_to: OptionalDay
    source_note: str
