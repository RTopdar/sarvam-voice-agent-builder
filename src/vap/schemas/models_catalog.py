from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from vap.models.enums import PriceUnit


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


class ModelOption(ModelInfo):
    model_config = ConfigDict(extra="forbid")

    prices: dict[PriceUnit, Decimal]
    price_known: bool
    warnings: list[str]
    stale: bool
