"""Sarvam realtime STT adapter (D-STT-1..6): manual endpointing, gated audio, lazy connect.

Where it sits: behind `audio_in.py`, which decides when an utterance starts and ends. This module
only speaks Sarvam's socket protocol: send the speech start, audio frames, and the speech end, then
read partials and finals back. Endpointing is manual, so the VAD in our code, not Sarvam, ends speech.
"""

import asyncio
import base64
import json
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack, suppress
from typing import Any

import structlog
from pydantic import SecretStr
from sarvamai import AsyncSarvamAI
from sarvamai.types import RealtimeAudioInput, RealtimeEnd, RealtimeSpeechEnd, RealtimeSpeechStart

from vap.core.constants import STT_MODEL
from vap.voice.connect_retry import open_socket
from vap.voice.protocols import SttClosed, SttConfig, SttEvent, SttFactory, SttFinal, SttPartial, SttSession

log = structlog.get_logger()

MAX_FRAME_BYTES = 16000  # per-frame cap on stream_type=fast; longer audio is split into frames
CLOSE_WAIT_S = 3.0  # how long close() waits for session.end, which carries the billed seconds

Connect = Callable[[SttConfig], AbstractAsyncContextManager[Any]]


def _sdk_connect(client: AsyncSarvamAI) -> Connect:
    """Adapt the SDK's realtime connect call to our `Connect` shape, with manual endpointing."""

    def connect(cfg: SttConfig) -> AbstractAsyncContextManager[Any]:
        extra: dict[str, Any] = {"keyterms": json.dumps(list(cfg.keyterms))} if cfg.keyterms else {}
        return client.speech_to_text_realtime_streaming.connect(
            language_code=cfg.language_code,
            model=STT_MODEL,
            sample_rate=str(cfg.sample_rate),
            stream_type=cfg.stream_type,  # type: ignore[arg-type]
            endpointing="manual",
            **extra,
        )

    return connect


class SarvamSttSession:
    """One lazily opened socket at a time; a dropped socket reconnects on the next begin_utterance."""

    def __init__(self, cfg: SttConfig, connect: Connect) -> None:
        self.closed = False
        self._cfg, self._connect = cfg, connect
        self._queue: asyncio.Queue[SttEvent | None] = asyncio.Queue()
        self._ws: Any = None
        self._stack = AsyncExitStack()
        self._reader: asyncio.Task[None] | None = None
        self._begun = 0  # utterance ids stay unique across reconnects

    async def begin_utterance(self) -> None:
        """Open the socket if needed, then send speech start. Reconnect happens here, not mid-utterance."""
        ws = self._ws or await self._open()
        await ws.send_realtime_speech_start(RealtimeSpeechStart())
        self._begun += 1

    async def send_audio(self, pcm: bytes) -> None:
        for i in range(0, len(pcm), MAX_FRAME_BYTES):
            if self._ws is None:  # socket died mid-utterance: the SttClosed event already told the caller
                return
            b64 = base64.b64encode(pcm[i : i + MAX_FRAME_BYTES]).decode()
            await self._ws.send_realtime_audio_input(RealtimeAudioInput(audio=b64))

    async def end_utterance(self) -> None:
        """Tell Sarvam the speech is over, so it returns the final (manual endpointing, D-STT-2)."""
        if self._ws is not None:
            await self._ws.send_realtime_speech_end(RealtimeSpeechEnd())

    async def events(self) -> AsyncIterator[SttEvent]:
        while (ev := await self._queue.get()) is not None:
            yield ev

    async def close(self) -> None:
        """Ask for session.end and wait briefly for the billed seconds, then drop the socket."""
        self.closed = True
        if self._ws is not None and self._reader is not None:
            with suppress(Exception):
                await self._ws.send_realtime_end(RealtimeEnd())
            await asyncio.wait([self._reader], timeout=CLOSE_WAIT_S)  # session.end carries the billed seconds
        await self._drop()
        self._queue.put_nowait(None)

    async def _open(self) -> Any:
        await self._drop()
        ws = await open_socket(self._stack, lambda: self._connect(self._cfg))
        self._ws = ws
        self._reader = asyncio.create_task(self._read(ws, self._begun))
        return ws

    async def _drop(self) -> None:
        reader, self._ws, self._reader = self._reader, None, None
        if reader is not None:
            reader.cancel()
            await asyncio.gather(reader, return_exceptions=True)  # caller cancellation still propagates
        stack, self._stack = self._stack, AsyncExitStack()
        with suppress(Exception):
            await stack.aclose()

    async def _read(self, ws: Any, base_id: int) -> None:
        """Read one socket until it ends, then report SttClosed with the billed seconds, if sent."""
        billed: float | None = None
        error: str | None = None
        try:
            while True:
                msg = await ws.recv()
                match msg.event:
                    case "transcript.partial":
                        self._queue.put_nowait(SttPartial(base_id + msg.utterance_idx, msg.text))
                    case "transcript.final":
                        self._queue.put_nowait(
                            SttFinal(base_id + msg.utterance_idx, msg.text, getattr(msg, "language", None))
                        )
                    case "session.end":
                        billed = msg.audio_duration_s
                        break  # the server keeps the socket open after session.end
                    case "error":
                        log.warning("stt_provider_error", code=msg.code, fatal=msg.is_fatal)
                        # a non-fatal error is logged and the socket stays up; a fatal one ends it
                        if msg.is_fatal:
                            error = msg.code
                            break
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - any socket end closes this connection
            if billed is None and error is None:
                error = type(exc).__name__
                log.warning("stt_socket_closed", error=error)
        if self._ws is ws:
            self._ws = None
        self._queue.put_nowait(SttClosed(billed, error))


def sarvam_stt_factory(api_key: SecretStr, connect: Connect | None = None) -> SttFactory:
    """Build the factory that makes one STT session per call; `connect` replaces the SDK in tests."""
    use =connect or _sdk_connect(AsyncSarvamAI(api_subscription_key=api_key.get_secret_value()))

    async def factory(cfg: SttConfig) -> SttSession:
        return SarvamSttSession(cfg, use)

    return factory
