"""Request and response shapes for latency measurements and probes."""

from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import Field, field_validator

from vap.models.enums import SampleSource, Stage
from vap.schemas.base import StrictModel
from vap.schemas.price import ModelId

NonNegInt = Annotated[int, Field(ge=0)]


class LatencySampleCreate(StrictModel):
    """One measurement to store. total_ms is required; the other timings are optional."""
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
    """Run the latency probe against 1 to 5 models, each runs times (1 to 10). Only one probe runs at a
    time."""
    model_ids: Annotated[list[ModelId], Field(min_length=1, max_length=5)]
    runs: Annotated[int, Field(ge=1, le=10)] = 3

    @field_validator("model_ids")
    @classmethod
    def _dedupe(cls, ids: list[str]) -> list[str]:
        return list(dict.fromkeys(ids))


class GapStats(StrictModel):
    """Response-gap percentiles, in milliseconds, for one group of turns."""
    n: int
    p50: int | None
    p90: int | None
    p95: int | None


class LatencyStats(StrictModel):
    """Latency summary for one model, stage and source. over_budget is true when the 90th percentile
    of later turns is above the response-gap budget (response-gap rows only).
    """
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
    """One day of latency for one model: median and 95th percentile time to first token."""
    day: date
    ttft_p50: int | None
    ttft_p95: int | None
    n: int
