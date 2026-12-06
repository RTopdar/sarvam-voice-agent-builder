from collections.abc import Sequence
from datetime import timedelta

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
    query = select(LatencySample).where(col(LatencySample.created_at) >= utcnow() - timedelta(days=days))
    if source is not None:
        query = query.where(col(LatencySample.source) == source)
    if model_id is not None:
        query = query.where(col(LatencySample.model_id) == model_id)
    if stage is not None:
        query = query.where(col(LatencySample.stage) == stage)
    query = query.order_by(col(LatencySample.created_at).desc()).limit(WINDOW_CAP)
    return (await session.execute(query)).scalars().all()
