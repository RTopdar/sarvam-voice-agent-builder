import asyncio
import contextlib
from dataclasses import replace
from decimal import Decimal

import pytest
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select
from tests.fakes.chat import content, finish, reasoning, tool_calls, usage
from tests.fakes.pipeline import TRANSFER_ARGS, SpyChat, caller_input, greeting_input, make_rig

from vap.core.constants import APOLOGY_TEXT, FALLBACK_TEXT, STT_MODEL, VAD_MODEL_ID
from vap.models import AgentRun, LatencySample, Message, ToolCall, UsageEvent
from vap.models.enums import MessageRole, RunStatus, SampleSource, Stage, TurnKind
from vap.repositories.conversations import count_tool_calls
from vap.runtime import pipeline
from vap.runtime.events import AgentTextDelta, AudioStart, AudioStop, ErrorEv, TurnDone
from vap.voice.protocols import TtsFailed

HELLO = [[content("Hello there."), content(" How can I help?"), usage(10, 8)]]


async def test_text_seam_turn_event_order(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    out = await rig.run(rig.state(), caller_input())
    kinds = [type(e).__name__ if not isinstance(e, bytes) else "bytes" for e in out]
    assert kinds[0] == "AudioStart" and kinds[-2:] == ["AudioStop", "TurnDone"]
    assert kinds.index("AgentTextDelta") < kinds.index("bytes")
    assert isinstance(out[0], AudioStart) and out[0].agent_id == rig.orch.id
    stop = out[-2]
    assert isinstance(stop, AudioStop) and stop.reason == "done"
    assert "".join(e.text for e in out if isinstance(e, AgentTextDelta)) == "Hello there. How can I help?"


async def test_reasoning_not_sent_to_tts(session_factory) -> None:
    rig = await make_rig(session_factory, [[reasoning("secret thought"), content("Hi."), usage(5, 20)]], HELLO)
    await rig.run(rig.state(), caller_input())
    assert [t for _, t in rig.tts_made[0].spoken] == ["Hi."]


async def test_tts_receives_sentences_under_500_chars(session_factory) -> None:
    long = [[content("word " * 300), usage(5, 300)]]
    rig = await make_rig(session_factory, long, HELLO)
    await rig.run(rig.state(), caller_input())
    spoken = [t for _, t in rig.tts_made[0].spoken]
    assert len(spoken) >= 3 and all(len(t) < 500 for t in spoken)


async def test_turn_done_cost_equals_sum_of_usage_events(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    out = await rig.run(rig.state(), caller_input(stt_audio_ms=2000))
    done = out[-1]
    assert isinstance(done, TurnDone)
    async with session_factory() as s:
        events = (await s.execute(select(UsageEvent))).scalars().all()
    assert {e.stage for e in events} == {Stage.stt, Stage.llm, Stage.tts}
    assert done.cost_inr is not None
    assert done.cost_inr == sum((e.cost_inr or Decimal(0) for e in events), Decimal(0))
    assert sum((u.cost_inr or Decimal(0) for u in done.usage), Decimal(0)) == done.cost_inr


async def test_stt_usage_uses_forwarded_audio_ms_and_is_estimated(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    await rig.run(rig.state(), caller_input(stt_audio_ms=3210))
    async with session_factory() as s:
        stt = (await s.execute(select(UsageEvent).where(col(UsageEvent.stage) == Stage.stt))).scalar_one()
    assert (stt.audio_ms, stt.estimated, stt.model_id) == (3210, True, STT_MODEL)


async def test_latency_samples_written_for_caller_turn(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    inp = caller_input(speech_end_at=rig.clock() - 0.5, eos_ms=700, stt_ms=150, stt_audio_ms=1000)
    out = await rig.run(rig.state(), inp)
    async with session_factory() as s:
        rows = (await s.execute(select(LatencySample))).scalars().all()
    by_stage = {r.stage: r for r in rows}
    assert set(by_stage) == {Stage.eos, Stage.stt, Stage.llm, Stage.tts, Stage.e2e}
    assert all(r.source == SampleSource.live for r in rows)
    assert by_stage[Stage.eos].model_id == VAD_MODEL_ID and by_stage[Stage.eos].total_ms == 700
    assert by_stage[Stage.e2e].model_id == rig.orch.model_name
    assert by_stage[Stage.e2e].total_ms >= 500
    done = out[-1]
    assert isinstance(done, TurnDone) and done.latency.gap_ms == by_stage[Stage.e2e].total_ms


async def test_e2e_sample_flags_first_caller_turn_even_after_greeting(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO * 3, HELLO)
    state = rig.state()
    await rig.run(state, greeting_input())
    for _ in range(2):
        inp = caller_input(speech_end_at=rig.clock() - 0.1, eos_ms=100, stt_ms=50, stt_audio_ms=500)
        await rig.run(state, inp)
    async with session_factory() as s:
        query = select(LatencySample).where(col(LatencySample.stage) == Stage.e2e)
        rows = (await s.execute(query)).scalars().all()
    assert sorted(r.first_turn for r in rows) == [False, True]


async def test_greeting_writes_no_eos_or_e2e(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    await rig.run(rig.state(), greeting_input())
    async with session_factory() as s:
        stages = {r.stage for r in (await s.execute(select(LatencySample))).scalars().all()}
    assert not stages & {Stage.eos, Stage.stt, Stage.e2e}
    assert Stage.greet in stages


async def test_greeting_cue_not_stored_as_user_message(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    await rig.run(rig.state(), greeting_input())
    async with session_factory() as s:
        roles = [m.role for m in (await s.execute(select(Message))).scalars().all()]
        run = (await s.execute(select(AgentRun))).scalar_one()
    assert roles == [MessageRole.assistant]
    assert run.greet_ms is not None and run.gap_ms is None


async def test_llm_error_speaks_apology_and_emits_error(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    rig.chats["front"].fail = True
    out = await rig.run(rig.state(), caller_input())
    assert [e.code for e in out if isinstance(e, ErrorEv)] == ["llm_failed"]
    assert [t for _, t in rig.tts_made[0].spoken] == [APOLOGY_TEXT]
    assert isinstance(out[-1], TurnDone)


async def test_length_truncated_empty_answer_speaks_fallback(session_factory) -> None:
    rig = await make_rig(session_factory, [[finish("length"), usage(5, 5)]], HELLO)
    await rig.run(rig.state(), caller_input())
    assert [t for _, t in rig.tts_made[0].spoken] == [FALLBACK_TEXT]


async def test_langfuse_payload_has_no_caller_name(session_factory, monkeypatch) -> None:
    @contextlib.contextmanager
    def recording(**kwargs):
        rig.langfuse.log.append(kwargs)
        yield

    monkeypatch.setattr("vap.runtime.tracing.propagate_attributes", recording)
    script = [[content("Hello Asha, how can I help?"), usage(5, 8)]]
    rig = await make_rig(session_factory, script, HELLO)
    await rig.run(rig.state(), caller_input("hi this is asha speaking"))
    assert rig.langfuse.log
    assert "asha" not in repr(rig.langfuse.log).lower()
    assert any(r.get("session_id") == str(rig.conv.id) for r in rig.langfuse.log)


async def test_logs_have_no_transcript_text(session_factory, monkeypatch) -> None:
    rig = await make_rig(session_factory, [[content("Sure, quokka."), usage(5, 8)]], HELLO)
    cap = structlog.testing.LogCapture()  # explicit loggers: global config may be cached by other tests
    for mod in ("vap.runtime.pipeline", "vap.runtime.tracing", "vap.services.latency_service"):
        monkeypatch.setattr(f"{mod}.log", structlog.wrap_logger(None, processors=[cap]))
    await rig.run(rig.state(), caller_input("my phrase is zebra"))
    logs = cap.entries
    assert logs
    assert "zebra" not in repr(logs) and "quokka" not in repr(logs)


async def test_cancel_persists_interrupted_turn(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    gen = rig.deps_run(rig.state(), caller_input())
    async for ev in gen:
        if isinstance(ev, bytes):
            break
    await gen.aclose()
    await asyncio.sleep(0)
    async with session_factory() as s:
        run = (await s.execute(select(AgentRun))).scalar_one()
        msg = (await s.execute(select(Message).where(col(Message.role) == MessageRole.assistant))).scalar_one()
        llm = (await s.execute(select(UsageEvent).where(col(UsageEvent.stage) == Stage.llm))).scalars().all()
    assert run.interrupted and msg.interrupted and len(llm) == 1
    assert isinstance(rig.chats["front"], SpyChat)


async def test_greeting_writes_one_greet_sample_and_no_e2e(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    await rig.run(rig.state(), greeting_input())
    async with session_factory() as s:
        stages = [r.stage for r in (await s.execute(select(LatencySample))).scalars().all()]
    assert stages.count(Stage.greet) == 1 and Stage.e2e not in stages


async def test_first_caller_turn_gap_recorded_with_index(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    state = rig.state()
    await rig.run(state, greeting_input())
    await rig.run(state, caller_input(speech_end_at=rig.clock() - 0.3))
    async with session_factory() as s:
        runs = (await s.execute(select(AgentRun).order_by(col(AgentRun.index)))).scalars().all()
    assert [(r.index, r.kind) for r in runs] == [(0, TurnKind.greeting), (1, TurnKind.caller)]
    assert runs[0].gap_ms is None and runs[1].gap_ms is not None and runs[1].gap_ms >= 300


async def test_cancel_stops_pumps_and_closes_tts_before_persist(session_factory, monkeypatch) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    rig.chats["front"].hang = True
    seen: dict[str, object] = {}
    real = pipeline._persist

    async def spy(deps, turn, result):  # noqa: ANN001, ANN202
        others = [t for t in asyncio.all_tasks() if t is not asyncio.current_task() and not t.done()]
        seen["pending"] = [t.get_coro().__qualname__ for t in others if ".pump_" in t.get_coro().__qualname__]  # type: ignore[union-attr]
        seen["closed"] = rig.tts_made[0].closed  # type: ignore[attr-defined]
        return await real(deps, turn, result)

    monkeypatch.setattr(pipeline, "_persist", spy)
    gen = rig.deps_run(rig.state(), caller_input())
    async for ev in gen:
        if isinstance(ev, bytes):
            break
    await gen.aclose()  # type: ignore[attr-defined]
    assert seen == {"pending": [], "closed": True}
    async with session_factory() as s:
        msg = (await s.execute(select(Message).where(col(Message.role) == MessageRole.assistant))).scalar_one()
    assert msg.content == "Hello there." and msg.interrupted


async def test_completed_turn_with_dead_tts_still_stores_assistant_message(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    real = rig.deps().tts_factory

    async def broken(cfg):  # noqa: ANN001, ANN202
        tts = await real(cfg)

        async def boom(_text: str) -> None:
            raise RuntimeError("tts down")

        tts.speak = boom  # type: ignore[method-assign]
        return tts

    deps = rig.deps()
    deps.tts_factory = broken
    out = [e async for e in pipeline.run_turn(deps, rig.state(), caller_input())]
    assert any(isinstance(e, ErrorEv) and e.code == "tts_failed" for e in out)
    async with session_factory() as s:
        msg = (await s.execute(select(Message).where(col(Message.role) == MessageRole.assistant))).scalar_one()
    assert msg.content == "Hello there. How can I help?" and not msg.interrupted


async def test_tts_failed_event_reports_the_error_and_ends_the_turn(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    real = rig.deps().tts_factory

    async def silent(cfg):  # noqa: ANN001, ANN202
        tts = await real(cfg)

        async def speak(_text: str) -> None:
            tts._queue.put_nowait(TtsFailed("ConnectionError"))  # noqa: SLF001

        tts.speak = speak  # type: ignore[method-assign]
        return tts

    deps = replace(rig.deps(), tts_factory=silent)
    async with asyncio.timeout(3):
        out = [e async for e in pipeline.run_turn(deps, rig.state(), caller_input())]
    assert [e.code for e in out if isinstance(e, ErrorEv)] == ["tts_failed"]
    assert isinstance(out[-1], TurnDone)


async def test_unknown_handoff_target_speaks_apology(session_factory) -> None:
    bad = TRANSFER_ARGS.replace("billing", "ghost")
    rig = await make_rig(session_factory, [[tool_calls(("c1", "transfer_to", bad)), usage(5, 5)]], HELLO)
    await rig.run(rig.state(), caller_input())
    assert APOLOGY_TEXT in [t for _, t in rig.tts_made[0].spoken]


async def test_greeting_without_session_start_has_no_greet_ms(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    state = rig.state()
    state.session_start_at = None
    out = await rig.run(state, greeting_input())
    done = out[-1]
    assert isinstance(done, TurnDone) and done.latency.greet_ms is None


async def test_turn_done_yielded_when_persist_fails(session_factory, monkeypatch) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)

    async def boom(*_a, **_k):  # noqa: ANN002, ANN003, ANN202
        raise RuntimeError("db down")

    monkeypatch.setattr(pipeline, "_persist", boom)
    out = await rig.run(rig.state(), caller_input())
    assert isinstance(out[-1], TurnDone) and out[-1].usage == []


async def test_tool_cap_uses_persisted_tool_call_count(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    async with session_factory() as s:
        for i in range(3):
            run = AgentRun(conversation_id=rig.conv.id, agent_id=rig.orch.id, index=i, kind=TurnKind.caller)
            s.add(run)
            await s.flush()
            s.add(ToolCall(conversation_id=rig.conv.id, run_id=run.id, agent_id=rig.orch.id, tool="t",
                           args_hash="h", idempotency_key=f"k{i}", status="ok", duration_ms=1))  # fmt: skip
        await s.commit()
        assert await count_tool_calls(s, rig.conv.id) == 3


async def test_cancel_during_open_turn_closes_the_row(session_factory, monkeypatch) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    created, gate, real = asyncio.Event(), asyncio.Event(), pipeline.open_turn

    async def slow(*args):  # noqa: ANN002, ANN202
        turn = await real(*args)
        created.set()
        await gate.wait()
        return turn

    monkeypatch.setattr(pipeline, "open_turn", slow)

    async def consume() -> None:
        async for _ in rig.deps_run(rig.state(), caller_input()):
            pass

    task = asyncio.create_task(consume())
    await created.wait()
    task.cancel()
    await asyncio.sleep(0.01)
    gate.set()
    await asyncio.gather(task, return_exceptions=True)
    async with session_factory() as s:
        run = (await s.execute(select(AgentRun))).scalar_one()
    assert run.interrupted and run.status != RunStatus.running


async def test_cancel_during_tts_connect_closes_the_row(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    entered = asyncio.Event()

    async def hang(cfg):  # noqa: ANN001, ANN202
        entered.set()
        await asyncio.Event().wait()

    deps = replace(rig.deps(), tts_factory=hang)

    async def consume() -> None:
        async for _ in pipeline.run_turn(deps, rig.state(), caller_input()):
            pass

    task = asyncio.create_task(consume())
    await entered.wait()
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    async with session_factory() as s:
        run = (await s.execute(select(AgentRun))).scalar_one()
    assert run.interrupted and run.status != RunStatus.running


@pytest.mark.parametrize("slow_step", ["tts_close", "persist"])
async def test_cancel_while_saving_a_finished_turn_keeps_it(session_factory, monkeypatch, slow_step) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    entered, release = asyncio.Event(), asyncio.Event()

    async def stall() -> None:
        entered.set()
        await release.wait()

    deps = rig.deps()
    if slow_step == "persist":
        real = pipeline._persist

        async def slow_persist(d, turn, result):  # noqa: ANN001, ANN202
            await stall()
            return await real(d, turn, result)

        monkeypatch.setattr(pipeline, "_persist", slow_persist)
    else:
        make = deps.tts_factory

        async def slow_close_tts(cfg):  # noqa: ANN001, ANN202
            tts = await make(cfg)
            tts.close = stall  # type: ignore[method-assign]
            return tts

        deps = replace(deps, tts_factory=slow_close_tts)

    async def consume() -> None:
        async for _ in pipeline.run_turn(deps, rig.state(), caller_input()):
            pass

    task = asyncio.create_task(consume())
    await entered.wait()
    task.cancel()
    await asyncio.sleep(0.01)
    assert not task.done()  # the next turn must not start before this one is saved
    release.set()
    await asyncio.gather(task, return_exceptions=True)
    assert task.cancelled()
    async with session_factory() as s:
        msg = (await s.execute(select(Message).where(col(Message.role) == MessageRole.assistant))).scalar_one()
    assert msg.content == "Hello there. How can I help?" and not msg.interrupted


async def test_opening_a_turn_does_not_reload_the_row(session_factory, monkeypatch) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)

    async def no_refresh(*_a: object, **_kw: object) -> None:
        raise AssertionError("every field open_turn's caller reads is set client-side")

    monkeypatch.setattr(AsyncSession, "refresh", no_refresh)
    out = await rig.run(rig.state(), caller_input())
    assert isinstance(out[-1], TurnDone)
