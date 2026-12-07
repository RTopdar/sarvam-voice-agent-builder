import asyncio
from collections.abc import Callable
from dataclasses import replace
from uuid import uuid4

from sqlmodel import col, select
from tests.fakes.chat import content, usage
from tests.fakes.pipeline import SpyChat, greeting_input, make_rig

from vap.core.config import get_settings
from vap.models import AgentRun, Conversation, Message, UsageEvent
from vap.models.enums import Stage
from vap.runtime import pipeline
from vap.runtime.call_session import CallSession
from vap.runtime.events import (
    AudioStart,
    AudioStop,
    CallEnded,
    ErrorEv,
    Ready,
    SpeechStart,
    TranscriptFinal,
    TurnDone,
)
from vap.voice.audio_in import AudioIn
from vap.voice.protocols import SttClosed, SttConfig, SttSession
from vap.voice.stubs import StubStt
from vap.voice.vad import FRAME_BYTES, VadConfig, VadGate

VAD = VadConfig(threshold=0.5, preroll_ms=400, hangover_ms=700, min_speech_ms=120)
FRAME_S = 0.032
HELLO = [[content("Hello there."), content(" How can I help?"), usage(10, 8)]]
TWO_SENTENCES = [[content("One. Two")]]  # then the model hangs: the turn stays running


class HangChat(SpyChat):
    async def _astream(self, *a, **kw):  # type: ignore[no-untyped-def]
        async for chunk in super()._astream(*a, **kw):
            yield chunk
        await asyncio.Event().wait()


class FailingStt(StubStt):
    async def begin_utterance(self) -> None:
        raise ConnectionError("down")


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


class Call:
    """A CallSession over stub providers; `voice` is the scripted per-frame speech flag."""

    def __init__(self, rig, session_factory, stt_cls=StubStt, **settings) -> None:  # type: ignore[no-untyped-def]
        self.rig, self.sent, self.frame = rig, [], 0
        self.voiced: Callable[[int], bool] = lambda _i: False
        rig.clock = self.clock = Clock()

        async def stt(cfg: SttConfig) -> SttSession:
            return stt_cls(cfg)

        gate = VadGate(VAD, lambda _f: 1.0 if self.voiced(self.frame) else 0.0)
        ai = AudioIn(gate, stt, SttConfig("en-IN"), clock=self.clock)
        deps = replace(rig.deps(), settings=get_settings().model_copy(update=settings))

        self.changed = asyncio.Event()

        async def send(ev) -> None:  # type: ignore[no-untyped-def]
            self.sent.append(ev)
            self.changed.set()

        self.session = CallSession(deps, rig.state(), ai, send)

    def fail_on(self, *types: type) -> None:
        async def send(ev) -> None:  # type: ignore[no-untyped-def]
            if isinstance(ev, types):
                raise ConnectionError("socket closed")
            self.sent.append(ev)
            self.changed.set()

        self.session._send = send  # noqa: SLF001

    async def speak(self, frames: int, tick: float = FRAME_S) -> None:
        for _ in range(frames):
            await self.session.on_audio(bytes(FRAME_BYTES))
            self.frame += 1
            self.clock.now += tick

    def talk(self, start: int, frames: int) -> None:
        self.voiced = lambda i: start <= i < start + frames

    async def until(self, pred: Callable[[], bool]) -> None:
        async with asyncio.timeout(3):
            while not pred():
                self.changed.clear()
                await self.changed.wait()

    def kinds(self, t: type) -> list:
        return [e for e in self.sent if isinstance(e, t)]


async def test_start_sends_ready_then_greeting_audio(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory)
    await call.session.start()
    await call.session.wait_turn()
    assert isinstance(call.sent[0], Ready) and call.sent[0].max_call_s == 900
    assert any(isinstance(e, bytes) for e in call.sent[1:])
    await call.session.end("client_end")


async def test_final_transcript_starts_turn(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory)
    await call.session.start()
    await call.session.wait_turn()
    call.sent.clear()
    call.clock.now += 60  # greeting playback is over
    call.talk(0, 12)
    await call.speak(50)
    await call.until(lambda: any(isinstance(e, AudioStop) for e in call.sent))
    assert [e.reason for e in call.kinds(AudioStop)] == ["done"]
    assert [e.text for e in call.kinds(TranscriptFinal)] == ["stub transcript"]
    assert any(isinstance(e, bytes) for e in call.sent)
    await call.session.wait_turn()
    await call.session.end("client_end")
    async with session_factory() as s:
        users = (await s.execute(select(Message).where(col(Message.role) == "user"))).scalars().all()
        runs = (await s.execute(select(AgentRun).order_by(col(AgentRun.index)))).scalars().all()
    assert [m.content for m in users] == ["stub transcript"]
    assert [r.eos_ms for r in runs] == [None, 704]  # 22 silent frames of 32 ms: the 700 ms hangover


async def _barge_in_call(session_factory, **settings) -> Call:  # type: ignore[no-untyped-def]
    rig = await make_rig(session_factory, TWO_SENTENCES, HELLO)
    rig.chats["front"] = HangChat(script=TWO_SENTENCES)
    call = Call(rig, session_factory, **settings)
    await call.session.start()
    await call.until(lambda: any(isinstance(e, bytes) for e in call.sent))
    call.talk(0, 40)
    return call


async def test_barge_in_cancels_turn_and_sends_audio_stop(session_factory) -> None:
    call = await _barge_in_call(session_factory)
    await call.speak(12)
    await call.until(lambda: bool(call.kinds(AudioStop)))
    stop = call.kinds(AudioStop)[0]
    assert stop.reason == "barge_in"
    assert not [e for e in call.sent[call.sent.index(stop) + 1 :] if isinstance(e, bytes)]
    assert not call.kinds(CallEnded)
    await call.session.end("client_end")


def _block_persist(monkeypatch) -> asyncio.Event:  # type: ignore[no-untyped-def]
    release, real = asyncio.Event(), pipeline._persist  # noqa: SLF001

    async def slow_persist(deps, turn, result):  # type: ignore[no-untyped-def]
        await release.wait()
        return await real(deps, turn, result)

    monkeypatch.setattr(pipeline, "_persist", slow_persist)
    return release


async def test_barge_in_does_not_block_audio_on_the_cancelled_turns_save(session_factory, monkeypatch) -> None:
    release = _block_persist(monkeypatch)
    call = await _barge_in_call(session_factory)
    await asyncio.wait_for(call.speak(14), 2)
    assert call.session.turn_running  # still saving
    assert [e.reason for e in call.kinds(AudioStop)] == ["barge_in"]  # once, not per frame
    release.set()
    await call.session.wait_turn()
    await call.session.end("client_end")


async def test_next_turn_waits_for_the_cancelled_turn_to_be_saved(session_factory, monkeypatch) -> None:
    release, opened, real_open = _block_persist(monkeypatch), [], pipeline._open  # noqa: SLF001

    async def spy_open(deps, state, inp):  # type: ignore[no-untyped-def]
        opened.append(inp)
        return await real_open(deps, state, inp)

    monkeypatch.setattr(pipeline, "_open", spy_open)
    call = await _barge_in_call(session_factory)
    call.talk(0, 12)
    await asyncio.wait_for(call.speak(50), 2)
    await call.until(lambda: bool(call.kinds(TranscriptFinal)))
    await asyncio.sleep(0.05)
    assert len(opened) == 1
    at_final = call.session._audio_in.forwarded_ms  # noqa: SLF001
    call.talk(call.frame, 6)  # more caller audio while the save is still blocked
    await call.speak(8)
    await call.session._audio_in.drain()  # noqa: SLF001
    assert call.session._audio_in.forwarded_ms > at_final  # noqa: SLF001
    release.set()
    async with asyncio.timeout(3):
        while len(opened) < 2:  # noqa: ASYNC110
            await asyncio.sleep(0.01)
    assert opened[1].stt_audio_ms == at_final  # the later audio belongs to the next utterance
    await call.session.end("client_end")


async def test_end_awaits_the_barged_in_turns_save(session_factory, monkeypatch) -> None:
    release = _block_persist(monkeypatch)
    call = await _barge_in_call(session_factory)
    await asyncio.wait_for(call.speak(12), 2)
    ending = asyncio.create_task(call.session.end("client_end"))
    await asyncio.sleep(0.05)
    assert not ending.done()
    release.set()
    await ending
    async with session_factory() as s:
        msgs = (await s.execute(select(Message).where(col(Message.role) == "assistant"))).scalars().all()
    assert [m.interrupted for m in msgs] == [True]


async def test_no_audio_yielded_after_cancel(session_factory) -> None:
    call = await _barge_in_call(session_factory)
    await call.speak(12)
    await call.until(lambda: bool(call.kinds(AudioStop)))
    await asyncio.sleep(0.05)
    after = call.sent[call.sent.index(call.kinds(AudioStop)[0]) + 1 :]
    assert not [e for e in after if isinstance(e, bytes | AudioStart | TurnDone)]
    assert call.session.turn_running is False
    await call.session.end("client_end")


async def test_barge_in_persists_truncated_interrupted_message(session_factory) -> None:
    call = await _barge_in_call(session_factory)
    await call.speak(12)
    await call.until(lambda: bool(call.kinds(AudioStop)))
    await call.session.end("client_end")
    async with session_factory() as s:
        msgs = (await s.execute(select(Message).where(col(Message.role) == "assistant"))).scalars().all()
    assert [(m.content, m.interrupted) for m in msgs] == [("One.", True)]


async def test_cancelled_turn_records_llm_usage_once_estimated(session_factory) -> None:
    call = await _barge_in_call(session_factory)
    await call.speak(12)
    await call.until(lambda: bool(call.kinds(AudioStop)))
    await call.session.end("client_end")
    async with session_factory() as s:
        rows = (await s.execute(select(UsageEvent).where(col(UsageEvent.stage) == Stage.llm))).scalars().all()
    assert len(rows) == 1 and rows[0].estimated is True


async def test_barge_in_during_client_playback_after_turn_finished(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory)
    await call.session.start()
    await call.session.wait_turn()
    assert call.session.turn_running is False
    call.talk(0, 40)
    await call.speak(12, tick=0)  # the greeting is still playing on the client
    await call.until(lambda: any(e.reason == "barge_in" for e in call.kinds(AudioStop)))
    await call.session.end("client_end")


async def test_playback_over_means_no_barge_in(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory)
    await call.session.start()
    await call.session.wait_turn()
    call.clock.now += 60  # the client finished playing long ago
    call.talk(0, 12)
    await call.speak(14)
    assert [e.reason for e in call.kinds(AudioStop)] == ["done"]
    await call.session.end("client_end")


async def test_echo_shorter_than_barge_in_min_does_not_interrupt(session_factory) -> None:
    call = await _barge_in_call(session_factory)
    call.talk(0, 6)  # about 190 ms of voice: over the VAD gate, under the 300 ms threshold
    await call.speak(8)
    assert not call.kinds(AudioStop) and call.session.turn_running
    await call.session.end("client_end")


async def test_stt_failure_emits_error_and_call_continues(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory, stt_cls=FailingStt)
    await call.session.start()
    await call.session.wait_turn()
    call.talk(0, 12)
    await call.speak(50)
    await call.until(lambda: any(isinstance(e, ErrorEv) for e in call.sent))
    assert call.kinds(ErrorEv)[0].code == "stt_unavailable"
    assert not call.kinds(CallEnded)
    await call.session.end("client_end")


async def test_max_duration_ends_call(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory, voice_max_call_s=1)
    await call.session.start()
    assert await asyncio.wait_for(call.session.wait_closed(), 3) == "max_duration"
    assert call.kinds(CallEnded)[0].reason == "max_duration"


async def test_idle_timeout_ends_call(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory, voice_idle_timeout_s=1)
    await call.session.start()
    await call.session.wait_turn()
    call.clock.now += 60  # greeting playback is over
    assert await asyncio.wait_for(call.session.wait_closed(), 3) == "idle"


async def test_end_is_idempotent_and_records_duration(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory)
    await call.session.start()
    await call.session.wait_turn()
    call.clock.now += 12.5
    await call.session.end("client_end")
    await call.session.end("idle")
    assert [e.reason for e in call.kinds(CallEnded)] == ["client_end"]
    assert await call.session.wait_closed() == "client_end"
    async with session_factory() as s:
        conv = (await s.execute(select(Conversation))).scalar_one()
    assert (conv.ended_reason, conv.duration_ms) == ("client_end", 12500)
    assert conv.ended_at is not None


async def test_barge_in_before_audio_start_sends_no_stale_turn_id(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory)
    call.session._turn_id = uuid4()  # noqa: SLF001  # left over from the previous turn
    call.session._start_turn(greeting_input())  # noqa: SLF001
    await call.session._interrupt()  # noqa: SLF001
    assert not call.kinds(AudioStop)
    await call.session.end("client_end")


async def test_send_failing_at_call_end_still_resolves_wait_closed(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory)
    await call.session.start()
    await call.session.wait_turn()
    call.fail_on(CallEnded)
    await call.session.end("client_end")
    assert await asyncio.wait_for(call.session.wait_closed(), 1) == "client_end"


async def test_send_failure_in_turn_does_not_hang_the_call(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory)
    call.fail_on(bytes)
    await call.session.start()
    await asyncio.wait_for(call.session.wait_turn(), 2)
    assert [e.code for e in call.kinds(ErrorEv)] == ["internal"]
    assert not call.session.turn_running
    await call.session.end("client_end")


async def test_event_reader_failure_ends_call_with_server_error(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory)
    await call.session.start()
    await call.session.wait_turn()
    call.fail_on(SpeechStart)
    call.clock.now += 60
    call.talk(0, 12)
    await call.speak(14)
    assert await asyncio.wait_for(call.session.wait_closed(), 3) == "server_error"
    assert call.kinds(CallEnded)[0].reason == "server_error"


async def test_long_agent_monologue_is_not_idle(session_factory) -> None:
    call = await _barge_in_call(session_factory, voice_idle_timeout_s=1)
    await asyncio.sleep(1.5)  # the turn is still running: the agent is talking, not the caller
    assert not call.kinds(CallEnded) and call.session.turn_running
    await call.session.end("client_end")


class BillingStt(StubStt):
    async def close(self) -> None:
        self._queue.put_nowait(SttClosed(1.5, None))
        await super().close()


async def _stt_rows_after_unfinished_speech(session_factory, stt_cls) -> tuple[Call, list[UsageEvent]]:  # type: ignore[no-untyped-def]
    rig = await make_rig(session_factory, HELLO, HELLO)
    call = Call(rig, session_factory, stt_cls=stt_cls)
    await call.session.start()
    await call.session.wait_turn()
    call.clock.now += 60
    call.talk(0, 12)
    await call.speak(12)  # hang up mid-sentence: no final transcript, so no turn carries this audio
    await call.session.end("client_end")
    async with session_factory() as s:
        rows = (await s.execute(select(UsageEvent).where(col(UsageEvent.stage) == Stage.stt))).scalars().all()
    return call, list(rows)


async def test_end_bills_stt_audio_after_the_last_final(session_factory) -> None:
    call, rows = await _stt_rows_after_unfinished_speech(session_factory, StubStt)
    forwarded = call.session._audio_in.forwarded_ms  # noqa: SLF001
    assert forwarded > 0
    assert [(r.audio_ms, r.estimated) for r in rows] == [(forwarded, True)]
    assert rows[0].cost_inr is not None


async def test_end_bills_the_provider_reported_stt_seconds(session_factory) -> None:
    _, rows = await _stt_rows_after_unfinished_speech(session_factory, BillingStt)
    assert [(r.audio_ms, r.estimated) for r in rows] == [(1500, False)]
