import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from pydantic import SecretStr, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from vap.api.v1.admin_latency import get_probe_streamer
from vap.core import constants
from vap.core.config import get_settings
from vap.models.base import utcnow
from vap.models.enums import SampleSource, Stage
from vap.models.latency import LatencySample
from vap.schemas.latency import LatencySampleCreate
from vap.services import latency_probe
from vap.services.latency_probe import measure_stream
from vap.services.latency_service import latency_stats, percentile, record_sample

URL = "/api/v1/admin/latency"


@dataclass
class Chunk:
    content: str = ""
    additional_kwargs: dict[str, Any] = field(default_factory=dict)
    usage_metadata: dict[str, int] | None = None
    response_metadata: dict[str, Any] = field(default_factory=dict)


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


async def _stream(clock: Clock, steps: list[tuple[float, Chunk]]) -> AsyncIterator[Chunk]:
    for advance, chunk in steps:
        clock.now += advance
        yield chunk


def sample(**kw: Any) -> LatencySampleCreate:
    base: dict[str, Any] = {
        "stage": Stage.llm,
        "model_id": "m1",
        "source": SampleSource.probe,
        "total_ms": 100,
        "ttft_ms": 50,
    }
    return LatencySampleCreate(**{**base, **kw})


def test_percentile_basic_and_empty() -> None:
    assert percentile([], 90) is None
    assert percentile(list(range(1, 11)), 90) == 9
    assert percentile([5, 1, 3], 50) == 3
    assert percentile([7], 95) == 7


async def test_measure_stream_separates_reasoning_and_content() -> None:
    clock = Clock()
    reasoning = {"reasoning_content": "hmm"}
    steps = [
        (0.1, Chunk(additional_kwargs=reasoning)),
        (0.1, Chunk(additional_kwargs=reasoning)),
        (0.3, Chunk("hi")),
        (0.5, Chunk("!", usage_metadata={"output_tokens": 10})),
    ]
    result = await measure_stream(_stream(clock, steps), clock)
    assert result.first_token_ms == 100
    assert result.ttft_ms == 500
    assert result.first_token_ms < result.ttft_ms
    assert result.total_ms == 1000
    assert result.output_tokens == 10
    assert result.tokens_per_s == pytest.approx(10 / 0.9)


async def test_measure_stream_no_reasoning_equal_first_and_ttft() -> None:
    clock = Clock()
    result = await measure_stream(_stream(clock, [(0.2, Chunk("a")), (0.2, Chunk("b"))]), clock)
    assert result.first_token_ms == result.ttft_ms == 200
    assert result.output_tokens is None
    assert result.tokens_per_s is None


async def test_measure_stream_no_content_gives_no_ttft() -> None:
    clock = Clock()
    result = await measure_stream(_stream(clock, [(0.2, Chunk(additional_kwargs={}))]), clock)
    assert result.ttft_ms is None
    assert result.first_token_ms is None


async def test_p90_reported_and_over_budget_flag_only_for_e2e(session: AsyncSession) -> None:
    for ms in [100] * 8 + [1500, 1600]:
        await record_sample(session, sample(stage=Stage.e2e, total_ms=ms, source=SampleSource.live))
        await record_sample(session, sample(stage=Stage.llm, total_ms=ms, source=SampleSource.live))
    stats = {s.stage: s for s in await latency_stats(session, 1000, None, None, None, 7)}
    assert stats[Stage.e2e].total_p90 == 1500
    assert stats[Stage.e2e].over_budget is True
    assert stats[Stage.llm].total_p90 == 1500
    assert stats[Stage.llm].over_budget is False


async def test_e2e_first_turn_split_and_budget_uses_later_turns(session: AsyncSession) -> None:
    for ms, flag in [(2000, True), (2400, True), (300, False), (500, False), (700, False), (400, None)]:
        await record_sample(
            session, sample(stage=Stage.e2e, total_ms=ms, source=SampleSource.live, first_turn=flag)
        )
    (e2e,) = await latency_stats(session, 1000, None, None, Stage.e2e, 7)
    assert e2e.first_turn is not None and e2e.later_turns is not None
    assert (e2e.first_turn.n, e2e.first_turn.p50, e2e.first_turn.p90) == (2, 2000, 2400)
    assert (e2e.later_turns.n, e2e.later_turns.p50, e2e.later_turns.p95) == (4, 400, 700)
    assert e2e.over_budget is False  # a slow first turn alone does not trip the budget
    assert e2e.budget_ms == 1000


async def test_non_e2e_stats_have_no_turn_split(session: AsyncSession) -> None:
    await record_sample(session, sample(stage=Stage.greet, source=SampleSource.live))
    (greet,) = await latency_stats(session, 1000, None, None, Stage.greet, 7)
    assert greet.first_turn is None and greet.later_turns is None


async def test_stats_group_by_model_and_source(session: AsyncSession) -> None:
    await record_sample(session, sample(model_id="a"))
    await record_sample(session, sample(model_id="b"))
    await record_sample(session, sample(model_id="a", source=SampleSource.live))
    stats = await latency_stats(session, 1000, None, None, None, 7)
    assert {(s.model_id, s.source) for s in stats} == {
        ("a", SampleSource.probe),
        ("b", SampleSource.probe),
        ("a", SampleSource.live),
    }
    assert [s.n for s in await latency_stats(session, 1000, SampleSource.live, None, None, 7)] == [1]


async def test_stats_empty_window_returns_empty_list(
    client: AsyncClient, admin_headers: dict[str, str]
) -> None:
    r = await client.get(URL, headers=admin_headers)
    assert (r.status_code, r.json()) == (200, [])


def test_negative_ms_rejected() -> None:
    with pytest.raises(ValidationError):
        sample(total_ms=-1)


async def test_failed_probe_recorded_with_error_and_excluded_from_percentiles(
    session: AsyncSession,
) -> None:
    await record_sample(session, sample(total_ms=100, ttft_ms=40))
    await record_sample(session, sample(total_ms=9000, ttft_ms=None, ok=False, error="ReadTimeout"))
    (stats,) = await latency_stats(session, 1000, None, None, None, 7)
    assert (stats.n, stats.ok_rate) == (2, 0.5)
    assert (stats.total_p90, stats.ttft_p50) == (100, 40)


def _set_key(client: AsyncClient, monkeypatch: pytest.MonkeyPatch, key: str | None) -> Any:
    app = client._transport.app  # type: ignore[attr-defined]  # noqa: SLF001
    settings = get_settings().model_copy(update={"sarvam_api_key": None if key is None else SecretStr(key)})
    monkeypatch.setattr(app.state, "settings", settings)
    return app


async def test_probe_without_key_503(
    client: AsyncClient,
    admin_headers: dict[str, str],
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _set_key(client, monkeypatch, None)  # a developer's .env may hold a real key
    r = await client.post(f"{URL}/probe", json={"model_ids": ["m"]}, headers=admin_headers)
    assert (r.status_code, r.json()["detail"]) == (503, "SARVAM_API_KEY not configured")
    assert await latency_stats(session, 1000, None, None, None, 7) == []


async def test_probe_records_samples_with_fake_streamer(
    client: AsyncClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _set_key(client, monkeypatch, "k-secret")
    calls: list[tuple[str, str]] = []

    def fake(model_id: str, prompt: str) -> AsyncIterator[Chunk]:
        calls.append((model_id, prompt))

        async def gen() -> AsyncIterator[Chunk]:
            yield Chunk("hi", usage_metadata={"output_tokens": 3})

        return gen()

    app.dependency_overrides[get_probe_streamer] = lambda: fake
    r = await client.post(
        f"{URL}/probe", json={"model_ids": ["m1", "m1", "m2"], "runs": 2}, headers=admin_headers
    )
    assert r.status_code == 200
    body = r.json()
    assert [(s["model_id"], s["n"], s["ok_rate"]) for s in body] == [("m1", 6, 1.0), ("m2", 6, 1.0)]
    assert len(calls) == 12
    assert {p for _, p in calls} == set(constants.PROBE_PROMPTS)
    assert "k-secret" not in r.text


async def test_probe_timeout_recorded_as_failure(
    client: AsyncClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _set_key(client, monkeypatch, "k-secret")
    monkeypatch.setattr(constants, "PROBE_TIMEOUT_S", 0.01)

    def slow(_model: str, _prompt: str) -> AsyncIterator[Chunk]:
        async def gen() -> AsyncIterator[Chunk]:
            await asyncio.sleep(5)
            yield Chunk("x")

        return gen()

    app.dependency_overrides[get_probe_streamer] = lambda: slow
    r = await client.post(f"{URL}/probe", json={"model_ids": ["m"], "runs": 1}, headers=admin_headers)
    (stats,) = r.json()
    assert (stats["n"], stats["ok_rate"], stats["total_p50"]) == (3, 0.0, None)
    listed = await latency_probe_errors(client)
    assert listed == {"TimeoutError"}


async def latency_probe_errors(client: AsyncClient) -> set[str | None]:
    app = client._transport.app  # type: ignore[attr-defined]  # noqa: SLF001
    async with app.state.session_factory() as db:
        from sqlmodel import select

        rows = (await db.execute(select(LatencySample))).scalars().all()
    return {r.error for r in rows}


async def test_series_groups_by_day(
    client: AsyncClient, admin_headers: dict[str, str], session: AsyncSession
) -> None:
    now = utcnow()
    for days_ago, ttft in [(0, 100), (0, 200), (2, 300)]:
        session.add(
            LatencySample(
                stage=Stage.llm,
                model_id="m",
                source=SampleSource.probe,
                total_ms=500,
                ttft_ms=ttft,
                created_at=now - timedelta(days=days_ago),
            )
        )
    await session.commit()
    r = await client.get(f"{URL}/series?model_id=m", headers=admin_headers)
    assert [(p["day"], p["ttft_p50"], p["ttft_p95"], p["n"]) for p in r.json()] == [
        ((now - timedelta(days=2)).date().isoformat(), 300, 300, 1),
        (now.date().isoformat(), 100, 200, 2),
    ]


@pytest.mark.parametrize("days", [0, 91])
async def test_days_out_of_range_422(client: AsyncClient, admin_headers: dict[str, str], days: int) -> None:
    assert (await client.get(f"{URL}?days={days}", headers=admin_headers)).status_code == 422
    r = await client.get(f"{URL}/series?model_id=m&days={days}", headers=admin_headers)
    assert r.status_code == 422


async def test_probe_rejects_more_than_five_models_422(
    client: AsyncClient, admin_headers: dict[str, str]
) -> None:
    body = {"model_ids": [f"m{i}" for i in range(6)]}
    assert (await client.post(f"{URL}/probe", json=body, headers=admin_headers)).status_code == 422
    r = await client.post(f"{URL}/probe", json={"model_ids": ["m"], "runs": 11}, headers=admin_headers)
    assert r.status_code == 422


async def test_latency_routes_admin_only(client: AsyncClient, user_headers: dict[str, str]) -> None:
    for method, path in [("GET", ""), ("GET", "/series"), ("POST", "/probe")]:
        assert (await client.request(method, URL + path)).status_code == 401
        assert (await client.request(method, URL + path, headers=user_headers)).status_code == 403


async def test_probe_guard_blocks_real_streamer(
    client: AsyncClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    import traceback

    _set_key(client, monkeypatch, "k-secret")
    # a BaseException escapes the app wrapped in an exception group, so match on the traceback
    with pytest.raises(BaseException) as caught:  # noqa: PT011
        await client.post(f"{URL}/probe", json={"model_ids": ["m"], "runs": 1}, headers=admin_headers)
    assert "network streamer used in tests" in "".join(traceback.format_exception(caught.value))


async def test_empty_stream_recorded_as_failure(
    client: AsyncClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _set_key(client, monkeypatch, "k-secret")

    def empty(_model: str, _prompt: str) -> AsyncIterator[Chunk]:
        async def gen() -> AsyncIterator[Chunk]:
            yield Chunk(additional_kwargs={"reasoning_content": "thinking"})

        return gen()

    app.dependency_overrides[get_probe_streamer] = lambda: empty
    r = await client.post(f"{URL}/probe", json={"model_ids": ["m"], "runs": 1}, headers=admin_headers)
    (stats,) = r.json()
    assert (stats["n"], stats["ok_rate"]) == (3, 0.0)
    assert await latency_probe_errors(client) == {"EmptyResponse"}


async def test_second_concurrent_probe_409(
    client: AsyncClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _set_key(client, monkeypatch, "k-secret")
    started, release = asyncio.Event(), asyncio.Event()

    def blocking(_model: str, _prompt: str) -> AsyncIterator[Chunk]:
        async def gen() -> AsyncIterator[Chunk]:
            started.set()
            await release.wait()
            yield Chunk("x")

        return gen()

    app.dependency_overrides[get_probe_streamer] = lambda: blocking
    body = {"model_ids": ["m"], "runs": 1}
    first = asyncio.create_task(client.post(f"{URL}/probe", json=body, headers=admin_headers))
    await started.wait()
    second = await client.post(f"{URL}/probe", json=body, headers=admin_headers)
    assert (second.status_code, second.json()["detail"]) == (409, "A probe is already running")
    release.set()
    assert (await first).status_code == 200
    third = await client.post(f"{URL}/probe", json=body, headers=admin_headers)
    assert third.status_code == 200


async def test_probe_total_deadline_stops_loop(
    client: AsyncClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _set_key(client, monkeypatch, "k-secret")
    monkeypatch.setattr(constants, "PROBE_TOTAL_TIMEOUT_S", 0.1)

    def slow(_model: str, _prompt: str) -> AsyncIterator[Chunk]:
        async def gen() -> AsyncIterator[Chunk]:
            await asyncio.sleep(0.04)
            yield Chunk("x")

        return gen()

    app.dependency_overrides[get_probe_streamer] = lambda: slow
    r = await client.post(f"{URL}/probe", json={"model_ids": ["m"], "runs": 10}, headers=admin_headers)
    assert r.status_code == 200
    assert 0 < r.json()[0]["n"] < 30


async def test_measure_stream_reads_usage_from_trailing_usage_only_chunk() -> None:
    # real ChatSarvam shape: with include_usage the final chunk has empty content and usage_metadata
    clock = Clock()
    steps = [
        (0.2, Chunk("hi")),
        (0.8, Chunk("!")),
        (0.0, Chunk("", usage_metadata={"input_tokens": 9, "output_tokens": 20, "total_tokens": 29})),
    ]
    result = await measure_stream(_stream(clock, steps), clock)
    assert result.output_tokens == 20
    assert result.tokens_per_s == pytest.approx(20 / 0.8)
    assert result.ttft_ms == 200


def test_real_streamer_does_not_pass_stream_options(monkeypatch: pytest.MonkeyPatch) -> None:
    # the Sarvam SDK rejects stream_options; usage arrives by default on a trailing chunk
    seen: dict[str, Any] = {}

    class FakeChat:
        def __init__(self, **kwargs: Any) -> None:
            seen.update(kwargs)

        def astream(self, _prompt: str) -> str:
            return "stream"

    monkeypatch.setattr(latency_probe, "ChatSarvam", FakeChat)
    assert latency_probe.sarvam_streamer(None)("m", "p") == "stream"
    assert "model_kwargs" not in seen
    assert "stream_options" not in str(seen)
    assert seen["max_tokens"] == constants.PROBE_MAX_TOKENS == 1024


async def test_measure_stream_usage_chunk_followed_by_chunk_without_usage() -> None:
    clock = Clock()
    usage = {"input_tokens": 21, "output_tokens": 3, "total_tokens": 24}
    steps = [
        (0.1, Chunk(additional_kwargs={"reasoning_content": "r"})),
        (0.1, Chunk("hi")),
        (0.1, Chunk("", usage_metadata=usage)),
        (0.1, Chunk("")),
    ]
    result = await measure_stream(_stream(clock, steps), clock)
    assert result.output_tokens == 3


async def _probe_errors(
    client: AsyncClient, headers: dict[str, str], mp: pytest.MonkeyPatch, chunks: list[Chunk]
) -> set[str | None]:
    app = _set_key(client, mp, "k-secret")

    def streamer(_model: str, _prompt: str) -> AsyncIterator[Chunk]:
        async def gen() -> AsyncIterator[Chunk]:
            for chunk in chunks:
                yield chunk

        return gen()

    app.dependency_overrides[get_probe_streamer] = lambda: streamer
    await client.post(f"{URL}/probe", json={"model_ids": ["m"], "runs": 1}, headers=headers)
    return await latency_probe_errors(client)


async def test_token_cap_with_reasoning_only_recorded_as_token_cap_reached(
    client: AsyncClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    chunks = [
        Chunk(additional_kwargs={"reasoning_content": "hmm"}),
        Chunk("", usage_metadata={"output_tokens": constants.PROBE_MAX_TOKENS}),
    ]
    assert await _probe_errors(client, admin_headers, monkeypatch, chunks) == {"TokenCapReached"}


async def test_finish_reason_length_recorded_as_token_cap_reached(
    client: AsyncClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    chunks = [
        Chunk(additional_kwargs={"reasoning_content": "hmm"}, response_metadata={"finish_reason": "length"})
    ]
    assert await _probe_errors(client, admin_headers, monkeypatch, chunks) == {"TokenCapReached"}


async def test_reasoning_only_under_cap_stays_empty_response(
    client: AsyncClient, admin_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    chunks = [
        Chunk(additional_kwargs={"reasoning_content": "hmm"}),
        Chunk("", usage_metadata={"output_tokens": 50}),
    ]
    assert await _probe_errors(client, admin_headers, monkeypatch, chunks) == {"EmptyResponse"}


async def test_probe_deadline_rolls_back_session(session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "PROBE_TOTAL_TIMEOUT_S", 0.05)
    rolled_back: list[bool] = []
    real_rollback = session.rollback

    async def spy() -> None:
        rolled_back.append(True)
        await real_rollback()

    monkeypatch.setattr(session, "rollback", spy)

    def hang(_model: str, _prompt: str) -> AsyncIterator[Chunk]:
        async def gen() -> AsyncIterator[Chunk]:
            await asyncio.sleep(1)
            yield Chunk("x")

        return gen()

    monkeypatch.setattr(constants, "PROBE_TIMEOUT_S", 5)
    await latency_probe.run_probe(session, hang, ["m"], 1)
    assert rolled_back == [True]


async def test_window_cap_applies_per_group(session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    from vap.repositories import latency as repo

    monkeypatch.setattr(repo, "WINDOW_CAP", 3)
    for _ in range(5):
        await record_sample(session, sample(model_id="busy"))
    await record_sample(session, sample(model_id="quiet"))
    rows = await repo.recent_samples(session, None, None, None, 7)
    counts = {m: sum(r.model_id == m for r in rows) for m in ("busy", "quiet")}
    assert counts == {"busy": 3, "quiet": 1}
