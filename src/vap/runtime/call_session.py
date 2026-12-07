"""One voice call: greeting, caller audio to turns, barge-in and call limits; transport-agnostic.

Where it sits: the WebSocket route feeds caller PCM into `on_audio`. `AudioIn` (VAD, then STT) reports
speech and finals, each final starts a turn in `run_turn` (LLM, TTS), and audio goes back out through
`send`. `send` is the only way out, so the WebSocket route and the tests drive the same object.
"""

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from contextlib import aclosing
from datetime import UTC, datetime
from typing import Literal, cast
from uuid import UUID

import structlog

from vap.models.enums import TurnKind
from vap.repositories.conversations import get_any
from vap.runtime.events import (
    AudioStart,
    AudioStop,
    CallEnded,
    ErrorEv,
    Ready,
    ServerEvent,
    SpeechEnd,
    SpeechStart,
    TranscriptFinal,
    TranscriptPartial,
)
from vap.runtime.pipeline import CallState, TurnDeps, TurnInput, run_turn
from vap.runtime.turn_store import record_stt_remainder
from vap.voice.audio_in import AudioIn, Final, Partial, SpeechBegan, SpeechFinished, SttFailed

log = structlog.get_logger()

Send = Callable[[ServerEvent | bytes], Awaitable[None]]
MS = 1000
PCM16_BYTES = 2
STT_CLOSE_TIMEOUT_S = 5.0  # a dead STT must not hold the call slot while it reconnects
CallReason = Literal["client_end", "max_duration", "idle", "auth_expired", "server_error"]


class CallSession:
    """Owns one call: at most one turn runs at a time, and barge-in cancels it.

    Turns run as background tasks, so the caller's audio keeps flowing while the agent talks.
    """

    def __init__(self, deps: TurnDeps, state: CallState, audio_in: AudioIn, send: Send) -> None:
        self._deps, self._state, self._audio_in, self._send = deps, state, audio_in, send
        self._clock = deps.clock
        self._turn: asyncio.Task[None] | None = None
        self._turn_id: UUID | None = None
        # when the audio already sent will finish playing: the agent counts as talking until then
        self._playing_until = 0.0
        self._billed_ms = 0
        self._last_run_id: UUID | None = None  # unlike _turn_id, survives the next turn's start
        self._speech_end_at = 0.0
        self._eos_ms: int | None = None
        self._background: list[asyncio.Task[None]] = []
        self._heard = asyncio.Event()
        self._reason: str | None = None
        self._closed: asyncio.Future[str] = asyncio.get_running_loop().create_future()

    @property
    def turn_running(self) -> bool:
        return self._turn is not None and not self._turn.done()

    async def start(self) -> None:
        """Send `ready`, start the reader and the call timers, then play the greeting turn."""
        s = self._deps.settings
        await self._send(Ready(
            conversation_id=self._state.conversation_id, output_sample_rate=s.tts_sample_rate,
            max_call_s=s.voice_max_call_s,
        ))  # fmt: skip
        self._background = [
            asyncio.create_task(self._read_events()),
            asyncio.create_task(self._watch_max()),
            asyncio.create_task(self._watch_idle()),
        ]
        self._start_turn(TurnInput(None, TurnKind.greeting, None, None, None, None, 0))

    async def on_audio(self, pcm: bytes) -> None:
        """Feed one chunk of caller PCM. Barge-in: enough speech while the agent is talking cuts it off."""
        if self._reason is not None:
            return
        await self._audio_in.push(pcm)
        # barge-in: a short noise is not enough; the caller must speak for barge_in_min_speech_ms
        if self._agent_busy() and self._audio_in.speech_ms >= self._deps.settings.barge_in_min_speech_ms:
            await self._interrupt()

    async def wait_turn(self) -> None:
        """Wait until the current turn task (if any) has finished, including its save."""
        if self._turn is not None:
            await asyncio.wait([self._turn])

    async def wait_closed(self) -> str:
        """Resolve with the end reason once `end()` has run."""
        return await asyncio.shield(self._closed)

    async def end(self, reason: str) -> None:
        """End the call once: cancel the turn, close STT, record billing and the end, send `call.ended`."""
        if self._reason is not None:
            return
        self._reason = reason
        me = asyncio.current_task()
        others = [t for t in self._background if t is not me]
        for task in others:
            task.cancel()
        try:
            await self._cancel_turn()  # run_turn persists the cut-off turn itself
            billed_s = None
            with contextlib.suppress(Exception):
                try:
                    async with asyncio.timeout(STT_CLOSE_TIMEOUT_S):
                        billed_s = await self._audio_in.close()
                except TimeoutError:
                    log.warning("call.stt_close_timeout")
                    await self._audio_in.abort()  # billed_s stays None: bill what we forwarded
            await self._record_stt_remainder(billed_s)
            await self._record_end(reason)
            await self._send_quietly(CallEnded(reason=cast("CallReason", reason)))
        finally:
            await asyncio.gather(*others, return_exceptions=True)
            self._closed.set_result(reason)

    async def _send_quietly(self, ev: ServerEvent | bytes) -> None:
        """Send without raising: used on the teardown path, where a dead client must not stop cleanup."""
        try:
            await self._send(ev)
        except Exception as exc:  # noqa: BLE001  # the client is gone; nothing else to tell it
            log.warning("call.send_failed", error=type(exc).__name__)

    async def _record_stt_remainder(self, billed_s: float | None) -> None:
        """Audio sent after the last final transcript belongs to no turn input: bill it to the last turn."""
        # max: a socket that died without session.end is missing from the billed seconds
        total = max(round((billed_s or 0) * MS), self._audio_in.forwarded_ms)
        remainder = total - self._billed_ms
        if remainder <= 0 or self._last_run_id is None:
            return
        try:
            async with self._deps.session_factory() as db:
                await record_stt_remainder(
                    db, self._deps.settings, self._last_run_id, remainder, estimated=billed_s is None
                )
        except Exception as exc:  # noqa: BLE001  # the call is over either way
            log.error("call.record_stt_failed", error=type(exc).__name__, audio_ms=remainder)

    async def _record_end(self, reason: str) -> None:
        """Store why and when the conversation ended, and its duration on the pipeline clock."""
        try:
            async with self._deps.session_factory() as db:
                conv = await get_any(db, self._state.conversation_id)
                if conv is not None:
                    conv.ended_at, conv.ended_reason = datetime.now(UTC), reason
                    began = self._state.session_start_at
                    conv.duration_ms = None if began is None else int((self._clock() - began) * MS)
                    db.add(conv)
                    await db.commit()
        except Exception as exc:  # noqa: BLE001  # the call is over either way
            log.error("call.record_end_failed", error=type(exc).__name__)

    def _start_turn(self, inp: TurnInput) -> None:
        self._turn_id = None  # the previous turn's id must not label this turn's AudioStop

        def opened(run_id: UUID) -> None:
            # only now is the audio billed; a turn that never opens leaves it to the next one
            self._last_run_id = run_id
            self._billed_ms += inp.stt_audio_ms

        inp.on_open = opened
        self._turn = asyncio.create_task(self._run_turn(inp))

    async def _run_turn(self, inp: TurnInput) -> None:
        """Forward one turn's events to the client. A failure here ends only this turn, not the call."""
        rate = self._deps.settings.tts_sample_rate
        try:
            async with aclosing(run_turn(self._deps, self._state, inp)) as events:
                async for ev in events:
                    if isinstance(ev, bytes):
                        # playback estimate: the audio's duration added to whatever is still queued
                        now = self._clock()
                        self._playing_until = max(self._playing_until, now) + len(ev) / PCM16_BYTES / rate
                    elif isinstance(ev, AudioStart):
                        self._turn_id = ev.turn_id
                    await self._send(ev)
        except Exception as exc:  # noqa: BLE001  # one bad turn must not hang or kill the call
            log.error("call.turn_failed", error=type(exc).__name__)
            await self._send_quietly(ErrorEv(code="internal", message="The turn failed"))
            if self._turn_id is not None:
                await self._send_quietly(AudioStop(turn_id=self._turn_id, reason="done"))

    def _agent_busy(self) -> bool:
        """True while a turn is running or its audio has not finished playing yet (barge-in is allowed)."""
        return self.turn_running or self._clock() < self._playing_until

    def _stop_turn(self) -> "asyncio.Task[None] | None":
        """Cancel the running turn (barge-in or call end) and return its task so the caller can wait."""
        task = self._turn
        if task is not None and not task.done() and not task.cancelling():
            task.cancel()  # once: a second cancel would hit the turn's own cleanup
        return task

    async def _cancel_turn(self) -> None:
        if task := self._stop_turn():
            await asyncio.wait([task])

    async def _interrupt(self) -> None:
        """Never waits for the cancelled turn's save: on_audio runs in the socket receive loop."""
        self._stop_turn()
        self._playing_until = 0.0
        # cleared: every frame re-enters here while the cancelled turn is still saving
        turn_id, self._turn_id = self._turn_id, None
        if turn_id is not None:
            await self._send(AudioStop(turn_id=turn_id, reason="barge_in"))

    async def _read_events(self) -> None:
        try:
            await self._dispatch_events()
        except Exception as exc:  # noqa: BLE001
            log.error("call.reader_failed", error=type(exc).__name__)
            await self.end("server_error")

    async def _dispatch_events(self) -> None:
        async for ev in self._audio_in.events():
            match ev:
                case SpeechBegan():
                    self._heard.set()
                    await self._send(SpeechStart())
                case SpeechFinished():
                    # eos_ms is the VAD silence wait (hangover), not STT time; the response gap starts
                    # at the last voiced frame, so the wait is subtracted from now
                    self._eos_ms = ev.at_ms - ev.last_voice_ms
                    self._speech_end_at = self._clock() - self._eos_ms / MS
                    await self._send(SpeechEnd())
                case Partial():
                    await self._send(TranscriptPartial(utterance_id=ev.utterance_id, text=ev.text))
                case Final():
                    await self._on_final(ev)
                case SttFailed():
                    await self._send(ErrorEv(code="stt_unavailable", message="Speech recognition failed"))

    async def _on_final(self, ev: Final) -> None:
        """Start the turn for one final transcript, after any running turn has been cut off and saved."""
        await self._send(TranscriptFinal(utterance_id=ev.utterance_id, text=ev.text, language=ev.language))
        if self._agent_busy():
            await self._interrupt()  # a full utterance always takes the floor
        forwarded = self._audio_in.forwarded_ms  # before the wait: later audio is the next utterance's
        await self.wait_turn()  # the next turn needs the previous one saved, barged-in or not
        inp = TurnInput(
            ev.text, TurnKind.caller, ev.utterance_id, self._speech_end_at, self._eos_ms, ev.eos_to_final_ms,
            forwarded - self._billed_ms,
        )  # fmt: skip
        self._start_turn(inp)

    async def _watch_max(self) -> None:
        """Hard cap on call length: ends the call with reason max_duration when the timer fires."""
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(self._deps.settings.voice_max_call_s):
                await asyncio.Event().wait()
        await self.end("max_duration")

    async def _watch_idle(self) -> None:
        """End the call after voice_idle_timeout_s without caller speech, unless someone is still talking."""
        while True:
            try:
                async with asyncio.timeout(self._deps.settings.voice_idle_timeout_s):
                    await self._heard.wait()
            except TimeoutError:
                if self._agent_busy() or self._audio_in.in_speech:
                    continue  # a long answer or a long caller turn is not silence
                await self.end("idle")
                return
            self._heard.clear()
