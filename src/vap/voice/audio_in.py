"""Audio-in relay: caller PCM -> VAD gate -> STT, with lazy connect, in-order buffering and one retry.

Where it sits: the first stop after the caller's microphone (over the WebSocket). It emits
SpeechBegan/SpeechFinished for the UI and turn timing, Partial captions, and a Final per utterance,
which the call session turns into an agent turn. Only gated speech reaches STT (D-STT-4).
"""

import asyncio
import time
from collections.abc import AsyncIterator, Callable
from contextlib import suppress
from dataclasses import dataclass

import structlog

from vap.voice.protocols import SttClosed, SttConfig, SttFactory, SttFinal, SttPartial, SttSession
from vap.voice.vad import SAMPLE_RATE, SpeechAudio, SpeechEnded, SpeechStarted, VadGate

log = structlog.get_logger()

# one resend of the whole utterance on a fresh connection; after that the utterance is given up
RETRIES_PER_UTTERANCE = 1
ABORT_CLOSE_TIMEOUT_S = 1.0
# shortcut: speech past one minute is dropped from its utterance; split it into two if callers hit this
MAX_UTTERANCE_BYTES = 60 * SAMPLE_RATE * 2


@dataclass(frozen=True)
class SpeechBegan:
    """The caller started speaking; `at_ms` is the first voiced frame of the run."""

    at_ms: int


@dataclass(frozen=True)
class SpeechFinished:
    """The caller stopped. `at_ms` is when the gate decided that (after the hangover);
    `last_voice_ms` is the end of the last voiced frame, so the difference is the silence wait."""

    at_ms: int
    last_voice_ms: int


@dataclass(frozen=True)
class Partial:
    """A live caption for an utterance; the text replaces the previous partial."""

    utterance_id: int
    text: str


@dataclass(frozen=True)
class Final:
    """The STT's final text for an utterance. `eos_to_final_ms` runs from end-of-speech sent to this."""

    utterance_id: int
    text: str
    language: str | None
    eos_to_final_ms: int | None


@dataclass(frozen=True)
class SttFailed:
    """The utterance could not be transcribed even after its retry; `reason` is a short code."""

    reason: str


InEvent = SpeechBegan | SpeechFinished | Partial | Final | SttFailed


class AudioIn:
    """push() never waits on the network: a worker task connects and sends the utterance buffer in order."""

    def __init__(
        self,
        vad: VadGate,
        stt_factory: SttFactory,
        cfg: SttConfig,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._vad, self._factory, self._cfg, self._clock = vad, stt_factory, cfg, clock
        self._out: asyncio.Queue[InEvent | None] = asyncio.Queue()
        self._session: SttSession | None = None
        self._reader: asyncio.Task[None] | None = None
        self._worker: asyncio.Task[None] | None = None
        self._wake, self._idle = asyncio.Event(), asyncio.Event()
        self._idle.set()
        self._stopping = False
        self._forwarded_bytes = 0
        self._billed: float | None = None
        self._begins = 0
        self._eos_at: dict[int, float] = {}  # by utterance id; outlives the next speech start
        self._reset_utterance()

    def _reset_utterance(self) -> None:
        # caller audio lives only here, from speech start until its final; never logged or persisted
        self._utt: list[bytes] = []
        self._utt_bytes = 0
        self._open = self._ending = self._begun = self._end_sent = self._truncated = False
        self._sent = self._retries = 0

    @property
    def forwarded_ms(self) -> int:
        """Milliseconds of audio actually sent to STT: this is the basis Sarvam bills (D-STT-4)."""
        return self._forwarded_bytes * 1000 // (2 * self._cfg.sample_rate)

    @property
    def buffered_bytes(self) -> int:
        """Bytes of the current utterance held in memory, not yet final."""
        return self._utt_bytes

    @property
    def in_speech(self) -> bool:
        return self._vad.in_speech

    @property
    def speech_ms(self) -> int:
        return self._vad.speech_ms

    async def push(self, pcm: bytes) -> None:
        """Run caller PCM through the VAD and queue the resulting events. Never waits on the network."""
        for ev in self._vad.push(pcm):
            match ev:
                case SpeechStarted():
                    self._reset_utterance()
                    self._utt, self._utt_bytes, self._open = [ev.preroll], len(ev.preroll), True
                    self._out.put_nowait(SpeechBegan(ev.at_ms))
                case SpeechAudio():
                    if self._utt_bytes + len(ev.pcm) <= MAX_UTTERANCE_BYTES:
                        self._utt.append(ev.pcm)
                        self._utt_bytes += len(ev.pcm)
                    elif not self._truncated:
                        self._truncated = True
                        log.warning("stt_utterance_truncated", max_bytes=MAX_UTTERANCE_BYTES)
                case SpeechEnded():
                    self._ending = True
                    self._out.put_nowait(SpeechFinished(ev.at_ms, ev.last_voice_ms))
            self._signal()

    async def events(self) -> AsyncIterator[InEvent]:
        """Yield events in order until `close()` pushes the end marker."""
        while (ev := await self._out.get()) is not None:
            yield ev

    async def drain(self) -> None:
        """Wait until everything gated so far has been handed to the STT session."""
        await self._idle.wait()

    async def close(self) -> float | None:
        """End an open utterance, close the STT socket, return the billed seconds (None if unknown)."""
        # shortcut: the gate has no end-of-stream flush, so a speech still open here is ended by us
        if self._open and not self._ending:
            self._ending = True
            self._signal()
        await self._idle.wait()
        self._stopping = True
        self._wake.set()
        if self._worker is not None:
            await self._worker
        reader = self._reader
        await self._drop_session()
        if reader is not None:
            with suppress(asyncio.CancelledError):
                await reader
        self._out.put_nowait(None)
        return self._billed

    async def abort(self) -> None:
        """For a `close()` that timed out: stop our tasks without waiting for the provider."""
        self._stopping = True
        tasks = [t for t in (self._worker, self._reader) if t is not None]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        with suppress(TimeoutError):
            async with asyncio.timeout(ABORT_CLOSE_TIMEOUT_S):
                await self._drop_session()
        self._out.put_nowait(None)

    def _signal(self) -> None:
        """Wake the worker task (started on first use) that does the network sends."""
        if self._worker is None:
            self._worker = asyncio.create_task(self._run())
        self._idle.clear()
        self._wake.set()

    def _has_work(self) -> bool:
        if not self._open:
            return False
        return not self._begun or self._sent < len(self._utt) or (self._ending and not self._end_sent)

    async def _run(self) -> None:
        while True:
            await self._wake.wait()
            self._wake.clear()
            if self._stopping:
                return
            try:
                await self._pump()
            except Exception as exc:  # noqa: BLE001 - any provider failure takes the retry path
                await self._drop_session()
                await self._fail(type(exc).__name__)
            if not self._has_work():
                self._idle.set()

    async def _pump(self) -> None:
        if not self._open:
            return
        if not self._begun:
            session = await self._session_ready()
            await session.begin_utterance()
            self._begins += 1
            self._begun, self._sent, self._end_sent = True, 0, False
        session = self._session
        assert session is not None  # noqa: S101 - set by _session_ready
        while self._begun and self._sent < len(self._utt):
            chunk = self._utt[self._sent]
            self._sent += 1
            await session.send_audio(chunk)
            self._forwarded_bytes += len(chunk)
        if self._begun and self._ending and not self._end_sent:
            self._end_sent = True
            # a session numbers its utterances from 0, one per successful begin_utterance
            self._eos_at[self._begins - 1] = self._clock()
            await session.end_utterance()

    async def _session_ready(self) -> SttSession:
        if self._session is None or self._session.closed:
            await self._drop_session()
            self._session = await self._factory(self._cfg)
            self._begins = 0
            self._eos_at.clear()
            self._reader = asyncio.create_task(self._read(self._session))
        return self._session

    async def _drop_session(self) -> None:
        session, self._session = self._session, None
        if session is not None:
            with suppress(Exception):
                await session.close()

    async def _read(self, session: SttSession) -> None:
        async for ev in session.events():
            match ev:
                case SttPartial():
                    self._out.put_nowait(Partial(ev.utterance_id, ev.text))
                case SttFinal():
                    self._on_final(ev)
                case SttClosed():
                    await self._on_closed(ev)

    def _on_final(self, ev: SttFinal) -> None:
        """Turn a provider final into our Final, timing it from the moment end-of-speech was sent."""
        eos_at = self._eos_at.pop(ev.utterance_id, None)
        eos_ms = None if eos_at is None else max(0, round((self._clock() - eos_at) * 1000))
        if self._end_sent:  # the utterance is done: clear its buffer before the next one starts
            self._reset_utterance()
        if not ev.text.strip():  # silence or noise can give an empty final: it is not a turn
            log.info("stt_empty_final_dropped", utterance_id=ev.utterance_id)
            return
        self._out.put_nowait(Final(ev.utterance_id, ev.text, ev.language, eos_ms))

    async def _on_closed(self, ev: SttClosed) -> None:
        """A socket ended: keep its billed seconds, and retry the open utterance unless we are stopping."""
        if ev.billed_audio_s is not None:
            self._billed = (self._billed or 0.0) + ev.billed_audio_s
        if self._open and not self._stopping:
            await self._fail(ev.error or "stt_closed")

    async def _fail(self, reason: str) -> None:
        if not self._open:
            return
        log.warning("stt_utterance_failed", reason=reason, retries=self._retries)
        if self._retries < RETRIES_PER_UTTERANCE:
            # the whole utterance buffer is resent on the next connection
            self._retries += 1
            self._begun = self._end_sent = False
            self._signal()
            return
        self._out.put_nowait(SttFailed(reason))
        self._reset_utterance()
        if not self._has_work():
            self._idle.set()
