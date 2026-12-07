"""Admin endpoints for latency: run probes, read statistics and the daily trend."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from vap.api.deps import SessionDep, SettingsDep
from vap.models.enums import SampleSource, Stage
from vap.schemas.latency import LatencyPoint, LatencyStats, ProbeRequest
from vap.services import latency_service as service
from vap.services.latency_probe import ProbeStreamer, probe_lock, run_probe, sarvam_streamer

router = APIRouter(prefix="/latency", tags=["admin-latency"])

Days = Annotated[int, Query(ge=1, le=90)]
# the probe response summarises only the last day
PROBE_STATS_DAYS = 1


def get_probe_streamer(settings: SettingsDep) -> ProbeStreamer:
    """Dependency that builds the probe's streamer from the configured Sarvam key. Tests replace it."""
    return sarvam_streamer(settings.sarvam_api_key)


@router.post("/probe", response_model=list[LatencyStats])
async def probe(
    data: ProbeRequest,
    session: SessionDep,
    settings: SettingsDep,
    streamer: Annotated[ProbeStreamer, Depends(get_probe_streamer)],
) -> list[LatencyStats]:
    """Run the latency probe for 1 to 5 models, each runs times (1 to 10), and return fresh statistics.
    Spends Sarvam API quota. Answers 503 when no API key is set and 409 when a probe is already running.
    """
    key = settings.sarvam_api_key
    if key is None or not key.get_secret_value():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "SARVAM_API_KEY not configured")
    # one run at a time (see latency_probe.probe_lock); a second request is refused, not queued
    if probe_lock.locked():
        raise HTTPException(status.HTTP_409_CONFLICT, "A probe is already running")
    async with probe_lock:
        await run_probe(session, streamer, data.model_ids, data.runs)
    stats: list[LatencyStats] = []
    for model_id in data.model_ids:
        stats += await service.latency_stats(
            session,
            settings.response_gap_budget_ms,
            SampleSource.probe,
            model_id,
            Stage.llm,
            PROBE_STATS_DAYS,
        )
    return stats


@router.get("", response_model=list[LatencyStats])
async def list_latency(
    session: SessionDep,
    settings: SettingsDep,
    source: SampleSource | None = None,
    model_id: str | None = None,
    stage: Stage | None = None,
    days: Days = 7,
) -> list[LatencyStats]:
    """Latency statistics for the last `days` days, optionally filtered by source, model or stage."""
    return await service.latency_stats(
        session, settings.response_gap_budget_ms, source, model_id, stage, days
    )


@router.get("/series", response_model=list[LatencyPoint])
async def latency_series(session: SessionDep, model_id: str, days: Days = 7) -> list[LatencyPoint]:
    """Daily median and 95th-percentile time to first token for one model."""
    return await service.latency_series(session, model_id, days)
