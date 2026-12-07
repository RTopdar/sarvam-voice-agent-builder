"""Provider-neutral STT/TTS contracts; adapters live in sarvam_*.py and stubs.py."""

from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from vap.models.agent import Agent


@dataclass(frozen=True)
class SttConfig:
    language_code: str
    sample_rate: Literal[8000, 16000] = 16000
    stream_type: str = "fast"
    keyterms: tuple[str, ...] = ()


@dataclass(frozen=True)
class SttPartial:
    """Whole live line so far (D-STT-1): replace, never append."""

    utterance_id: int
    text: str


@dataclass(frozen=True)
class SttFinal:
    utterance_id: int
    text: str
    language: str | None


@dataclass(frozen=True)
class SttClosed:
    """One socket ended; the session reconnects on the next begin_utterance."""

    billed_audio_s: float | None
    error: str | None


SttEvent = SttPartial | SttFinal | SttClosed


class SttSession(Protocol):
    closed: bool

    async def begin_utterance(self) -> None: ...
    async def send_audio(self, pcm: bytes) -> None: ...
    async def end_utterance(self) -> None: ...
    def events(self) -> AsyncIterator[SttEvent]: ...
    async def close(self) -> None: ...


SttFactory = Callable[[SttConfig], Awaitable[SttSession]]


@dataclass(frozen=True)
class TtsConfig:
    model: str
    speaker: str
    language_code: str
    sample_rate: int
    pace: float | None = None
    pitch: float | None = None
    loudness: float | None = None


@dataclass(frozen=True)
class TtsAudio:
    pcm: bytes


@dataclass(frozen=True)
class TtsSegmentDone:
    pass


@dataclass(frozen=True)
class TtsFailed:
    """The pending sentences will never be voiced; `reason` is a code or class name, never provider text."""

    reason: str


TtsEvent = TtsAudio | TtsSegmentDone | TtsFailed

MAX_TTS_CHARS = 500


class TtsSession(Protocol):
    async def speak(self, text: str) -> None:
        """Convert and flush one sentence; ValueError when len(text) >= MAX_TTS_CHARS."""
        ...

    async def reconfigure(self, cfg: TtsConfig) -> None:
        """Handoff voice change and barge-in: drop the socket and pending audio, reconnect lazily."""
        ...

    def audio(self) -> AsyncIterator[TtsEvent]: ...
    async def close(self) -> None: ...


TtsFactory = Callable[[TtsConfig], Awaitable[TtsSession]]


def tts_config_for(agent: Agent, language: str, sample_rate: int) -> TtsConfig:
    v = agent.voice
    return TtsConfig(
        model=v["model"],
        speaker=v["speaker"],
        language_code=language,
        sample_rate=sample_rate,
        pace=v.get("pace"),
        pitch=v.get("pitch"),
        loudness=v.get("loudness"),
    )
