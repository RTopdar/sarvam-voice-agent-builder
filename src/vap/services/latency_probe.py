"""Latency probe. Sends fixed prompts to a chat model through the Sarvam API, times each streamed answer
and stores the results as samples. It runs only when an admin asks, because every run spends API quota."""

import asyncio
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any, Protocol

import structlog
from langchain_sarvam import ChatSarvam
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession

from vap.core import constants
from vap.models.enums import SampleSource, Stage
from vap.schemas.latency import LatencySampleCreate
from vap.services.latency_service import record_sample

log = structlog.get_logger()

MS = 1000

# one probe at a time process-wide: each run spends real API quota
probe_lock = asyncio.Lock()


class ChunkLike(Protocol):
    content: Any
    additional_kwargs: dict[str, Any]


# (model id, prompt) -> stream of chunks; a replaceable seam, so tests need no network
ProbeStreamer = Callable[[str, str], AsyncIterator[ChunkLike]]


@dataclass(frozen=True)
class TimedResult:
    """Timings of one streamed answer, in milliseconds. first_token_ms counts reasoning or content;
    ttft_ms counts visible content only.
    """
    first_token_ms: int | None
    ttft_ms: int | None
    total_ms: int
    output_tokens: int | None
    tokens_per_s: float | None
    hit_token_cap: bool


async def measure_stream(
    chunks: AsyncIterator[ChunkLike], clock: Callable[[], float] = time.monotonic
) -> TimedResult:
    """Consume a chat stream and time it. Speed is output tokens per second over the time after the first
    token."""
    start = clock()
    first_token: float | None = None
    first_content: float | None = None
    tokens: int | None = None
    finish_reason: str | None = None
    async for chunk in chunks:
        # usage arrives by default on a trailing empty-content chunk (the SDK rejects stream_options)
        usage = getattr(chunk, "usage_metadata", None) or {}
        tokens = usage.get("output_tokens", tokens)
        finish_reason = (getattr(chunk, "response_metadata", None) or {}).get("finish_reason", finish_reason)
        has_content = bool(chunk.content)
        if first_token is None and (has_content or chunk.additional_kwargs.get("reasoning_content")):
            first_token = clock()
        if first_content is None and has_content:
            first_content = clock()
    end = clock()
    first_token_ms = None if first_token is None else round((first_token - start) * MS)
    total_ms = round((end - start) * MS)
    speed = None
    if tokens is not None and first_token_ms is not None and total_ms > first_token_ms:
        speed = tokens / ((total_ms - first_token_ms) / MS)
    return TimedResult(
        first_token_ms=first_token_ms,
        ttft_ms=None if first_content is None else round((first_content - start) * MS),
        total_ms=total_ms,
        output_tokens=tokens,
        tokens_per_s=speed,
        # langchain_sarvam drops finish_reason on streams, so completion tokens >= cap is the real signal
        hit_token_cap=finish_reason == "length"
        or (tokens is not None and tokens >= constants.PROBE_MAX_TOKENS),
    )


def sarvam_streamer(api_key: SecretStr | None) -> ProbeStreamer:
    """Build a streamer backed by ChatSarvam. The key is handed to the client and never logged here."""
    def stream(model_id: str, prompt: str) -> AsyncIterator[ChunkLike]:
        # by-name kwargs via dict: the stubs only know the field aliases
        fields: dict[str, Any] = {
            "model_name": model_id,
            "streaming": True,
            "max_tokens": constants.PROBE_MAX_TOKENS,
            "sarvam_api_key": api_key,
        }
        llm = ChatSarvam(**fields)
        return llm.astream(prompt)  # type: ignore[return-value]

    return stream


async def _one_call(streamer: ProbeStreamer, model_id: str, prompt: str) -> LatencySampleCreate:
    """Time one prompt. A failure becomes a failed sample rather than an exception."""
    base = {"stage": Stage.llm, "model_id": model_id, "source": SampleSource.probe}
    started = time.monotonic()
    try:
        async with asyncio.timeout(constants.PROBE_TIMEOUT_S):
            timed = await measure_stream(streamer(model_id, prompt))
    except Exception as exc:  # noqa: BLE001 - any provider failure is a data point, not a crash
        # class name only: the message may echo request data
        elapsed = round((time.monotonic() - started) * MS)
        return LatencySampleCreate(**base, total_ms=elapsed, ok=False, error=type(exc).__name__)
    if timed.ttft_ms is None:
        error = "TokenCapReached" if timed.hit_token_cap else "EmptyResponse"
        return LatencySampleCreate(**base, total_ms=timed.total_ms, ok=False, error=error)
    fields = {k: v for k, v in vars(timed).items() if k != "hit_token_cap"}
    return LatencySampleCreate(**base, ok=True, **fields)


async def run_probe(session: AsyncSession, streamer: ProbeStreamer, model_ids: list[str], runs: int) -> None:
    """Run every prompt the given number of times for each model, storing each result. Stops at the total
    deadline; the session is rolled back then.
    """
    # sequential on purpose: concurrent calls would distort each other's timings
    try:
        async with asyncio.timeout(constants.PROBE_TOTAL_TIMEOUT_S):
            for model_id in model_ids:
                for _ in range(runs):
                    for prompt in constants.PROBE_PROMPTS:
                        await record_sample(session, await _one_call(streamer, model_id, prompt))
    except TimeoutError:
        await session.rollback()  # the deadline may have cut a commit mid-flight
        log.warning("latency.probe_deadline", limit_s=constants.PROBE_TOTAL_TIMEOUT_S)
