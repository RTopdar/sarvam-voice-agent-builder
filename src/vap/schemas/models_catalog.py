"""Chat models as Sarvam lists them, and the options the admin UI shows with prices and warnings."""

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
    """One chat model from Sarvam's catalog. Fields this app does not use are ignored."""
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
    """Reasoning settings for the admin UI: whether it can be turned off, whether it is on by default,
    and the levels a model accepts.
    """
    can_disable: bool | None
    default_on: bool | None
    efforts: list[str]
    default_effort: str | None


class ModelOption(StrictModel):
    """A model with its prices in rupees and any warnings for admins. stale is true when the list
    came from an earlier fetch.
    """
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
