"""STT billing and teardown edge cases of CallSession: turns that never open, and a dead STT at hang-up."""

import asyncio
from dataclasses import replace

from sqlmodel import col, select
from tests.fakes.pipeline import caller_input, make_rig
from tests.test_call_session import HELLO, Call

from vap.models import AgentRun, Message, UsageEvent
from vap.models.enums import Stage, TurnKind
from vap.runtime import call_session, pipeline
from vap.voice.stubs import StubStt


async def _stt_rows(session_factory) -> list[UsageEvent]:  # type: ignore[no-untyped-def]
    async with session_factory() as s:
        rows = await s.execute(select(UsageEvent).where(col(UsageEvent.stage) == Stage.stt))
    return list(rows.scalars().all())


async def _greeted(session_factory, **kw) -> Call:  # type: ignore[no-untyped-def]
    call = Call(await make_rig(session_factory, HELLO, HELLO), session_factory, **kw)
    await call.session.start()
    await call.session.wait_turn()
    call.clock.now += 60  # greeting playback is over
    call.talk(0, 12)
    return call


async def test_turn_that_never_opened_still_bills_its_stt_audio(session_factory, monkeypatch) -> None:
    real_open = pipeline.open_turn

    async def failing_open(session, state, inp):  # type: ignore[no-untyped-def]
        if inp.kind is TurnKind.caller:
            raise ConnectionError("db down")
        return await real_open(session, state, inp)

    monkeypatch.setattr(pipeline, "open_turn", failing_open)
    call = await _greeted(session_factory)
    await call.speak(50)
    await call.until(lambda: any(getattr(e, "code", None) == "internal" for e in call.sent))
    await call.session.end("client_end")
    forwarded = call.session._audio_in.forwarded_ms  # noqa: SLF001
    assert forwarded > 0
    assert sum(r.audio_ms for r in await _stt_rows(session_factory)) == forwarded


async def test_turn_cancelled_before_its_row_keeps_the_caller_line(session_factory, monkeypatch) -> None:
    loading, release, real_load = asyncio.Event(), asyncio.Event(), pipeline.load_turn_context

    async def slow_load(session, state):  # type: ignore[no-untyped-def]
        loading.set()
        await release.wait()
        return await real_load(session, state)

    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory)
    monkeypatch.setattr(pipeline, "load_turn_context", slow_load)
    call.session._start_turn(caller_input("refund please", stt_audio_ms=900))  # noqa: SLF001
    await loading.wait()
    task = call.session._stop_turn()  # noqa: SLF001
    release.set()
    assert task is not None
    await asyncio.wait([task])
    async with session_factory() as s:
        lines = (await s.execute(select(Message.content))).scalars().all()
    assert list(lines) == ["refund please"]
    assert [r.audio_ms for r in await _stt_rows(session_factory)] == [900]


async def test_stt_audio_is_billed_to_a_greeting_that_never_played(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory)

    async def no_voice(cfg):  # type: ignore[no-untyped-def]
        raise ConnectionError("tts down")

    call.session._deps = replace(call.session._deps, tts_factory=no_voice)  # noqa: SLF001
    await call.session.start()
    await call.session.wait_turn()
    call.talk(0, 12)
    await call.speak(12)  # no final: only the call end can bill this
    await call.session.end("client_end")
    async with session_factory() as s:
        greeting = (await s.execute(select(AgentRun))).scalar_one()
    assert [r.run_id for r in await _stt_rows(session_factory)] == [greeting.id]


class HangingStt(StubStt):
    async def end_utterance(self) -> None:
        await asyncio.Event().wait()


async def test_dead_stt_does_not_hold_the_call_open_and_bills_an_estimate(session_factory, monkeypatch) -> None:
    monkeypatch.setattr(call_session, "STT_CLOSE_TIMEOUT_S", 0.1)
    call = await _greeted(session_factory, stt_cls=HangingStt)
    await call.speak(12)
    await asyncio.wait_for(call.session.end("client_end"), 2)
    forwarded = call.session._audio_in.forwarded_ms  # noqa: SLF001
    assert forwarded > 0
    assert [(r.audio_ms, r.estimated) for r in await _stt_rows(session_factory)] == [(forwarded, True)]
    me = asyncio.current_task()
    await asyncio.sleep(0)
    left = [t for t in asyncio.all_tasks() if t is not me and "AudioIn" in repr(t.get_coro())]
    assert not left
