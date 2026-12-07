"""Sarvam streaming TTS adapter (D-TTS-1..6): linear16 PCM, one socket per agent, flush per sentence."""

import asyncio
import base64
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack, suppress
from typing import Any

import structlog
from pydantic import SecretStr
from sarvamai import AsyncSarvamAI

from vap.voice.connect_retry import open_socket
from vap.voice.protocols import (
    MAX_TTS_CHARS,
    TtsAudio,
    TtsConfig,
    TtsEvent,
    TtsFactory,
    TtsFailed,
    TtsSegmentDone,
    TtsSession,
)

log = structlog.get_logger()

KEEPALIVE_S = 30.0  # the server closes an idle socket at 60 s (D-TTS-2)

Connect = Callable[[TtsConfig], AbstractAsyncContextManager[Any]]


def _sdk_connect(client: AsyncSarvamAI) -> Connect:
    def connect(cfg: TtsConfig) -> AbstractAsyncContextManager[Any]:
        return client.text_to_speech_streaming.connect(model=cfg.model, send_completion_event=True)  # type: ignore[arg-type]

    return connect


def _configure_kwargs(cfg: TtsConfig) -> dict[str, Any]:
    kw: dict[str, Any] = {
        "target_language_code": cfg.language_code,
        "speaker": cfg.speaker,
        "speech_sample_rate": cfg.sample_rate,
        "output_audio_codec": "linear16",
    }
    optional = {"pace": cfg.pace, "pitch": cfg.pitch, "loudness": cfg.loudness}
    kw.update({k: v for k, v in optional.items() if v is not None})
    return kw


class SarvamTtsSession:
    def __init__(self, cfg: TtsConfig, connect: Connect) -> None:
        self._cfg, self._connect = cfg, connect
        self._queue: asyncio.Queue[TtsEvent | None] = asyncio.Queue()
        self._ws: Any = None
        self._stack = AsyncExitStack()
        self._tasks: list[asyncio.Task[None]] = []
        self._opening: asyncio.Task[Any] | None = None
        self._pending = 0  # flushed sentences still waiting for their completion event

    def prewarm(self) -> None:
        """Connect now, so it overlaps the LLM's time to first token; the first speak() waits for it."""
        self._opening = asyncio.create_task(self._open())

    async def speak(self, text: str) -> None:
        if len(text) >= MAX_TTS_CHARS:
            raise ValueError(f"tts text must be under {MAX_TTS_CHARS} chars, got {len(text)}")
        ws = await self._ready()
        self._pending += 1  # before the awaits: the completion event can race the return
        try:
            await ws.convert(text)
            await ws.flush()  # D-TTS-4: without it short sentences never synthesise
        except BaseException:
            self._pending = max(0, self._pending - 1)
            raise

    async def reconfigure(self, cfg: TtsConfig) -> None:
        await self._abort_prewarm()
        await self._drop()
        self._cfg = cfg
        self._queue.put_nowait(None)  # ends iterators on the old queue; stale audio must not play
        self._queue = asyncio.Queue()

    async def audio(self) -> AsyncIterator[TtsEvent]:
        queue = self._queue
        while (ev := await queue.get()) is not None:
            yield ev

    async def close(self) -> None:
        await self._abort_prewarm()
        await self._drop()
        self._queue.put_nowait(None)

    async def _ready(self) -> Any:
        opening, self._opening = self._opening, None
        if opening is not None:
            await opening  # a failed prewarm surfaces here
        return self._ws or await self._open()

    async def _abort_prewarm(self) -> None:
        """Not part of _drop(): _open() calls that, from inside the prewarm task."""
        opening, self._opening = self._opening, None
        if opening is not None:
            opening.cancel()
            await asyncio.gather(opening, return_exceptions=True)

    async def _open(self) -> Any:
        await self._drop()
        ws = await open_socket(self._stack, lambda: self._connect(self._cfg))
        await ws.configure(**_configure_kwargs(self._cfg))
        self._ws = ws
        self._tasks = [
            asyncio.create_task(self._read(ws, self._queue)),
            asyncio.create_task(self._keepalive(ws)),
        ]
        return ws

    async def _drop(self) -> None:
        tasks, self._tasks, self._ws, self._pending = self._tasks, [], None, 0
        for task in tasks:
            task.cancel()
        # gather: a failed task is collected, while cancellation of our caller still propagates
        await asyncio.gather(*tasks, return_exceptions=True)
        stack, self._stack = self._stack, AsyncExitStack()
        with suppress(Exception):
            await stack.aclose()

    async def _keepalive(self, ws: Any) -> None:
        while True:
            await asyncio.sleep(KEEPALIVE_S)
            await ws.ping()

    async def _read(self, ws: Any, queue: "asyncio.Queue[TtsEvent | None]") -> None:
        reason = ""
        try:
            while True:
                msg = await ws.recv()
                if msg.type == "audio":
                    queue.put_nowait(TtsAudio(base64.b64decode(msg.data.audio)))
                elif msg.type == "event" and msg.data.event_type == "final":
                    self._pending = max(0, self._pending - 1)
                    queue.put_nowait(TtsSegmentDone())
                elif msg.type == "error":
                    code = getattr(msg.data, "code", None)
                    log.warning("tts_provider_error", code=code)
                    if self._pending:  # the failed sentence will never get its completion event
                        reason = str(code)
                        break
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - socket ended; the next speak reconnects
            reason = type(exc).__name__
            log.warning("tts_socket_closed", error=reason)
        if self._ws is ws:
            self._ws = None
            if self._pending:  # unblock a turn waiting on sentences that will never finish
                queue.put_nowait(TtsFailed(reason))
            self._pending = 0


def sarvam_tts_factory(api_key: SecretStr, connect: Connect | None = None) -> TtsFactory:
    use = connect or _sdk_connect(AsyncSarvamAI(api_subscription_key=api_key.get_secret_value()))

    async def factory(cfg: TtsConfig) -> TtsSession:
        session = SarvamTtsSession(cfg, use)
        session.prewarm()
        return session

    return factory
