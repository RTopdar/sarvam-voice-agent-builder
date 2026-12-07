"""Latency samples: timings of LLM calls, speech and the gap before the agent answers. Written by
the latency probe and by live calls; read by the admin latency views."""

from uuid import UUID

from sqlalchemy import Column, Enum, Index
from sqlmodel import Field

from vap.models.base import IdTimestamps
from vap.models.enums import SampleSource, Stage


class LatencySample(IdTimestamps, table=True):
    """One timed measurement. Statistics are computed from these rows over a time window
    (services/latency_service.py).
    """
    __tablename__ = "latency_sample"  # type: ignore
    __table_args__ = (
        Index("ix_latency_sample_model_created", "model_id", "created_at"),
        Index("ix_latency_sample_created_at", "created_at"),
    )

    stage: Stage = Field(sa_column=Column(Enum(Stage, name="latency_stage"), nullable=False))
    model_id: str
    source: SampleSource = Field(
        sa_column=Column(Enum(SampleSource, name="latency_source"), nullable=False)
    )
    first_token_ms: int | None = None
    ttft_ms: int | None = None
    total_ms: int
    output_tokens: int | None = None
    tokens_per_s: float | None = None
    ok: bool = True
    error: str | None = None
    conversation_id: UUID | None = None
    first_turn: bool | None = None  # e2e only: the caller's first input; NULL on older rows and other stages
