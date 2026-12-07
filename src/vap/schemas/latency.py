from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import Field, field_validator

from vap.models.enums import SampleSource, Stage
from vap.schemas.base import StrictModel
from vap.schemas.price import ModelId

NonNegInt = Annotated[int, Field(ge=0)]


class LatencySampleCreate(StrictModel):
    stage: Stage
    model_id: ModelId
    source: SampleSource
    total_ms: NonNegInt
    first_token_ms: NonNegInt | None = None
    ttft_ms: NonNegInt | None = None
    output_tokens: NonNegInt | None = None
    tokens_per_s: Annotated[float, Field(ge=0)] | None = None
    ok: bool = True
    error: str | None = None
    conversation_id: UUID | None = None
    first_turn: bool | None = None


class ProbeRequest(StrictModel):
    model_ids: Annotated[list[ModelId], Field(min_length=1, max_length=5)]
    runs: Annotated[int, Field(ge=1, le=10)] = 3

    @field_validator("model_ids")
    @classmethod
    def _dedupe(cls, ids: list[str]) -> list[str]:
        return list(dict.fromkeys(ids))


class GapStats(StrictModel):
    n: int
    p50: int | None
    p90: int | None
    p95: int | None


class LatencyStats(StrictModel):
    model_id: str
    stage: Stage
    source: SampleSource
    n: int
    ok_rate: float
    ttft_p50: int | None
    ttft_p90: int | None
    ttft_p95: int | None
    total_p50: int | None
    total_p90: int | None
    total_p95: int | None
    tokens_per_s_p50: float | None
    over_budget: bool
    budget_ms: int  # response gap budget `over_budget` is judged against
    first_turn: GapStats | None = None  # e2e only: gap after the caller's first input
    later_turns: GapStats | None = None  # e2e only: every later turn (rows without a flag count here)


class LatencyPoint(StrictModel):
    day: date
    ttft_p50: int | None
    ttft_p95: int | None
    n: int
