"""Queries on latency samples."""

from collections.abc import Sequence
from datetime import timedelta

from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from vap.models.base import utcnow
from vap.models.enums import SampleSource, Stage
from vap.models.latency import LatencySample

WINDOW_CAP = 2000


async def recent_samples(
    session: AsyncSession,
    source: SampleSource | None,
    model_id: str | None,
    stage: Stage | None,
    days: int,
) -> Sequence[LatencySample]:
    """Samples from the last `days` days, newest first. Only the newest WINDOW_CAP rows are kept per group."""
    # newest WINDOW_CAP rows per (model, stage, source), so a busy group cannot starve the others
    rank = func.row_number().over(
        partition_by=(col(LatencySample.model_id), col(LatencySample.stage), col(LatencySample.source)),
        order_by=col(LatencySample.created_at).desc(),
    )
    inner = select(col(LatencySample.id).label("id"), rank.label("rank")).where(
        col(LatencySample.created_at) >= utcnow() - timedelta(days=days)
    )
    if source is not None:
        inner = inner.where(col(LatencySample.source) == source)
    if model_id is not None:
        inner = inner.where(col(LatencySample.model_id) == model_id)
    if stage is not None:
        inner = inner.where(col(LatencySample.stage) == stage)
    ranked = inner.subquery()
    query = (
        select(LatencySample)
        .join(ranked, ranked.c.id == col(LatencySample.id))
        .where(ranked.c.rank <= WINDOW_CAP)
        .order_by(col(LatencySample.created_at).desc())
    )
    return (await session.execute(query)).scalars().all()
