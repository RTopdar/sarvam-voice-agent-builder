from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, Strict

from vap.models.enums import PriceUnit
from vap.schemas.base import StrictModel


class ReasoningInfo(BaseModel):
    """Parsed from the upstream payload, so unknown keys are ignored and optional ones tolerated."""

    model_config = ConfigDict(extra="ignore")

    can_disable: bool | None = None
    default_on: bool | None = None
    efforts: list[str] = Field(default_factory=list)
    default_effort: str | None = None


class ModelInfo(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    display_name: str = ""
    context_length: int | None = None
    supports_tools: bool = False
    access: str = "standard"
    beta: bool = False
    reasoning: ReasoningInfo | None = None
    default_parameters: dict[str, object] = Field(default_factory=dict)


class ReasoningRead(StrictModel):
    can_disable: bool | None
    default_on: bool | None
    efforts: list[str]
    default_effort: str | None


class ModelOption(StrictModel):
    id: str
    display_name: str
    context_length: int | None
    supports_tools: bool
    access: str
    beta: bool
    reasoning: ReasoningRead | None
    default_parameters: dict[str, object]
    prices: dict[Annotated[PriceUnit, Strict(False)], Annotated[Decimal, Strict(False)]]
    price_known: bool
    warnings: list[str]
    stale: bool
