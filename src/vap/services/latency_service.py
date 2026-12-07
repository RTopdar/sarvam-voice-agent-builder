"""Latency statistics: turns stored samples into medians and 90th and 95th percentiles, and flags when
the response gap goes over budget."""

import math
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.retry import db_retry
from vap.models.enums import SampleSource, Stage
from vap.models.latency import LatencySample
from vap.repositories import latency as repo
from vap.schemas.latency import GapStats, LatencyPoint, LatencySampleCreate, LatencyStats

log = structlog.get_logger()



def percentile[Number: (int, float)](values: Sequence[Number], q: float) -> Number | None:
    """Nearest-rank percentile, q in (0, 100]."""
    if not 0 < q <= 100:
        raise ValueError("q must be in (0, 100]")
    if not values:
        return None
    ordered = sorted(values)
    return ordered[math.ceil(q / 100 * len(ordered)) - 1]


async def record_sample(session: AsyncSession, sample: LatencySampleCreate) -> LatencySample:
    """Store one sample and commit it."""
    row = LatencySample(**sample.model_dump())
    session.add(row)
    await session.commit()
    log.info("latency.sample", model_id=row.model_id, stage=row.stage, ok=row.ok)
    return row


def _gap_stats(rows: Sequence[LatencySample]) -> GapStats:
    """Percentiles of total time over the successful rows."""
    total = [r.total_ms for r in rows if r.ok]
    p50, p90, p95 = (percentile(total, q) for q in (50, 90, 95))
    return GapStats(n=len(total), p50=p50, p90=p90, p95=p95)


def _stats(rows: Sequence[LatencySample], budget_ms: int) -> LatencyStats:
    """Summary for one group of samples that share a model, stage and source."""
    first = rows[0]
    good = [r for r in rows if r.ok]
    ttft = [r.ttft_ms for r in good if r.ttft_ms is not None]
    total = [r.total_ms for r in good]
    speeds = [r.tokens_per_s for r in good if r.tokens_per_s is not None]
    total_p90 = percentile(total, 90)
    is_e2e = first.stage == Stage.e2e
    first_turn = _gap_stats([r for r in rows if r.first_turn]) if is_e2e else None
    later_turns = _gap_stats([r for r in rows if not r.first_turn]) if is_e2e else None
    return LatencyStats(
        model_id=first.model_id,
        stage=first.stage,
        source=first.source,
        n=len(rows),
        budget_ms=budget_ms,
        ok_rate=len(good) / len(rows),
        ttft_p50=percentile(ttft, 50),
        ttft_p90=percentile(ttft, 90),
        ttft_p95=percentile(ttft, 95),
        total_p50=percentile(total, 50),
        total_p90=total_p90,
        total_p95=percentile(total, 95),
        tokens_per_s_p50=percentile(speeds, 50),
        # judged on later turns only; the first turn is reported separately in first_turn
        over_budget=later_turns is not None and later_turns.p90 is not None and later_turns.p90 > budget_ms,
        first_turn=first_turn,
        later_turns=later_turns,
    )


@db_retry
async def latency_stats(
    session: AsyncSession,
    budget_ms: int,
    source: SampleSource | None,
    model_id: str | None,
    stage: Stage | None,
    days: int,
) -> list[LatencyStats]:
    """Statistics per (model, stage, source) group for the last `days` days."""
    rows = await repo.recent_samples(session, source, model_id, stage, days)
    groups: dict[tuple[str, Stage, SampleSource], list[LatencySample]] = defaultdict(list)
    for row in rows:
        groups[(row.model_id, row.stage, row.source)].append(row)
    return [_stats(group, budget_ms) for _, group in sorted(groups.items())]


@db_retry
async def latency_series(session: AsyncSession, model_id: str, days: int) -> list[LatencyPoint]:
    """Daily time-to-first-token percentiles for one model. Failed samples are left out."""
    rows = await repo.recent_samples(session, None, model_id, None, days)
    by_day: dict = defaultdict(list)
    for row in rows:
        if row.ok:
            stamp = row.created_at
            by_day[(stamp.astimezone(UTC) if stamp.tzinfo else stamp).date()].append(row)
    return [
        LatencyPoint(
            day=day,
            ttft_p50=percentile(ttft := [r.ttft_ms for r in group if r.ttft_ms is not None], 50),
            ttft_p95=percentile(ttft, 95),
            n=len(group),
        )
        for day, group in sorted(by_day.items())
    ]
