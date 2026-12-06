from uuid import UUID

from sqlalchemy import Index

from vap.models.base import IdTimestamps
from vap.models.enums import SampleSource, Stage


class LatencySample(IdTimestamps, table=True):
    __tablename__ = "latency_sample"  # type: ignore
    __table_args__ = (Index("ix_latency_sample_model_created", "model_id", "created_at"),)

    stage: Stage
    model_id: str
    source: SampleSource
    first_token_ms: int | None = None
    ttft_ms: int | None = None
    total_ms: int
    output_tokens: int | None = None
    tokens_per_s: float | None = None
    ok: bool = True
    error: str | None = None
    conversation_id: UUID | None = None
