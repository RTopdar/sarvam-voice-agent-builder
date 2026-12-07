import asyncio
from collections.abc import Callable

from vap.voice import audio_in
from vap.voice.audio_in import AudioIn, Final, InEvent, Partial, SpeechBegan, SpeechFinished, SttFailed
from vap.voice.protocols import SttClosed, SttConfig, SttFinal, SttSession
from vap.voice.stubs import StubStt
from vap.voice.vad import FRAME_BYTES, VadConfig, VadGate

CFG = VadConfig(threshold=0.5, preroll_ms=400, hangover_ms=700, min_speech_ms=120)
FRAME_MS = 32


class RecStt(StubStt):
    """Records the call order; subclasses add faults."""

    def __init__(self, cfg: SttConfig) -> None:
        super().__init__(cfg)
        self.calls: list[tuple[str, bytes]] = []

    async def begin_utterance(self) -> None:
        self.calls.append(("begin", b""))
        await super().begin_utterance()

    async def send_audio(self, pcm: bytes) -> None:
        self.calls.append(("audio", pcm))
        await super().send_audio(pcm)

    async def end_utterance(self) -> None:
        self.calls.append(("end", b""))
        await super().end_utterance()


class DyingStt(RecStt):
    """The socket drops on the second audio send, once; later sends are lost until the next begin."""

    def __init__(self, cfg: SttConfig) -> None:
        super().__init__(cfg)
        self.dead = False
        self.died = False

    async def begin_utterance(self) -> None:
        self.dead = False
        await super().begin_utterance()

    async def send_audio(self, pcm: bytes) -> None:
        self.calls.append(("audio", pcm))
        if self.dead:
            return
        if not self.died and sum(c[0] == "audio" for c in self.calls) == 2:
            self.died = self.dead = True
            self._queue.put_nowait(SttClosed(None, "drop"))

    async def end_utterance(self) -> None:
        self.calls.append(("end", b""))
        if not self.dead:
            self._queue.put_nowait(SttFinal(self._utterance, "hello", "en-IN"))


class BrokenStt(RecStt):
    async def begin_utterance(self) -> None:
        raise ConnectionError("down")


class Harness:
    def __init__(self, stt_cls: type[RecStt] = RecStt, pattern: Callable[[int], bool] = lambda i: 10 <= i < 20) -> None:
        self.sessions: list[RecStt] = []
        self.cfgs: list[SttConfig] = []
        self.delay = 0.0
        self.now = [0.0]
        calls = iter(range(10**6))

        async def factory(cfg: SttConfig) -> SttSession:
            self.cfgs.append(cfg)
            await asyncio.sleep(self.delay)
            self.sessions.append(stt_cls(cfg))
            return self.sessions[-1]

        gate = VadGate(CFG, lambda _f: 1.0 if pattern(next(calls)) else 0.0)
        self.ai = AudioIn(gate, factory, SttConfig("en-IN"), clock=lambda: self.now[0])

    async def feed(self, frames: int, start: int = 0) -> None:
        for i in range(start, start + frames):
            await self.ai.push(bytes([i % 251 + 1]) * FRAME_BYTES)

    async def finish(self) -> list[InEvent]:
        await self.ai.drain()
        await self.ai.close()
        return [e async for e in self.ai.events()]


async def test_no_audio_forwarded_during_silence() -> None:
    h = Harness()
    await h.feed(0)
    h.ai._vad._prob = lambda _f: 0.0  # noqa: SLF001
    await h.feed(60)
    evs = await h.finish()
    assert (h.sessions, h.ai.forwarded_ms, evs) == ([], 0, [])


async def test_preroll_sent_first_after_connect() -> None:
    h = Harness()
    await h.feed(60)
    await h.finish()
    first = h.sessions[0].calls
    assert [c[0] for c in first[:2]] == ["begin", "audio"]
    assert first[1][1] == b"".join(bytes([i % 251 + 1]) * FRAME_BYTES for i in range(14))


async def test_frames_buffered_while_connecting_keep_order() -> None:
    h = Harness()
    h.delay = 0.05
    await h.feed(60)
    await h.finish()
    sent = b"".join(c[1] for c in h.sessions[0].calls if c[0] == "audio")
    assert sent == b"".join(bytes([i % 251 + 1]) * FRAME_BYTES for i in range(42))


async def test_endpointing_markers_follow_vad() -> None:
    h = Harness()
    await h.feed(60)
    evs = await h.finish()
    kinds = [c[0] for c in h.sessions[0].calls]
    assert (kinds[0], kinds[-1], kinds.count("end")) == ("begin", "end", 1)
    assert [type(e) for e in evs if isinstance(e, SpeechBegan | SpeechFinished)] == [SpeechBegan, SpeechFinished]


async def test_forwarded_ms_counts_only_gated_audio() -> None:
    h = Harness()
    await h.feed(100)
    await h.finish()
    assert h.ai.forwarded_ms == 42 * FRAME_MS


async def test_disconnect_mid_utterance_reconnects_and_resends() -> None:
    h = Harness(DyingStt)
    await h.feed(60)
    evs = await h.finish()
    calls = h.sessions[0].calls
    audio = [c[1] for c in calls if c[0] == "audio"]
    resent = audio[audio.index(audio[0], 1) :] if audio.count(audio[0]) > 1 else []
    assert [c[0] for c in calls].count("begin") == 2
    assert b"".join(resent) == b"".join(bytes([i % 251 + 1]) * FRAME_BYTES for i in range(42))
    assert h.ai.forwarded_ms == sum(map(len, audio)) * 1000 // 32000
    assert [e.text for e in evs if isinstance(e, Final)] == ["hello"]


async def test_second_failure_emits_stt_failed() -> None:
    h = Harness(BrokenStt)
    await h.feed(60)
    evs = await h.finish()
    assert [e for e in evs if isinstance(e, SttFailed)] == [SttFailed("ConnectionError")]
    assert len(h.sessions) == 2


async def test_empty_final_dropped() -> None:
    class Blank(RecStt):
        async def end_utterance(self) -> None:
            self._queue.put_nowait(SttFinal(0, "  ", None))

    h = Harness(Blank)
    await h.feed(60)
    evs = await h.finish()
    assert [e for e in evs if isinstance(e, Final)] == []


async def test_utterance_buffer_released_after_final() -> None:
    h = Harness()
    await h.feed(60)
    await h.ai.drain()
    await asyncio.sleep(0.01)
    assert h.ai.buffered_bytes == 0
    await h.finish()


async def test_eos_to_final_ms_measured() -> None:
    now = [1.0]

    class Timed(RecStt):
        async def end_utterance(self) -> None:
            now[0] += 0.15
            self._queue.put_nowait(SttFinal(0, "hi", "en-IN"))

    h = Harness(Timed)
    h.now = now
    h.ai._clock = lambda: now[0]  # noqa: SLF001
    await h.feed(60)
    evs = await h.finish()
    assert [e.eos_to_final_ms for e in evs if isinstance(e, Final)] == [150]


async def test_sample_rate_is_parameter() -> None:
    h = Harness()
    h.ai._cfg = SttConfig("en-IN", sample_rate=8000)  # noqa: SLF001
    await h.feed(60)
    await h.finish()
    assert h.cfgs[0].sample_rate == 8000


async def test_partials_pass_through() -> None:
    h = Harness()
    await h.feed(60)
    evs = await h.finish()
    assert any(isinstance(e, Partial) for e in evs)


async def test_late_final_is_timed_from_its_own_end_of_speech() -> None:
    class Held(RecStt):
        async def end_utterance(self) -> None:
            self.calls.append(("end", b""))

    h = Harness(Held, pattern=lambda i: 10 <= i < 20 or 60 <= i < 70)
    h.now[0] = 100.0
    await h.feed(50)
    await h.ai.drain()  # first utterance ended at 100.0, no final yet
    h.now[0] = 100.2
    await h.feed(15, start=50)  # the caller speaks again
    await h.ai.drain()
    h.now[0] = 100.3
    h.sessions[0]._queue.put_nowait(SttFinal(0, "one", None))  # noqa: SLF001
    await asyncio.sleep(0.01)
    evs = await h.finish()
    assert [e.eos_to_final_ms for e in evs if isinstance(e, Final)] == [300]


async def test_utterance_buffer_is_capped(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(audio_in, "MAX_UTTERANCE_BYTES", 40 * FRAME_BYTES)
    h = Harness(pattern=lambda i: i >= 10)  # the caller never stops talking
    await h.feed(200)
    assert 0 < h.ai.buffered_bytes <= 40 * FRAME_BYTES
    await h.finish()
