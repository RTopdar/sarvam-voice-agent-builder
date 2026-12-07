"""Provider-neutral STT/TTS contracts; adapters live in sarvam_*.py and stubs.py."""

from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from vap.models.agent import Agent


@dataclass(frozen=True)
class SttConfig:
    """Settings for one STT connection. `stream_type` "fast" gives earlier partials (D-STT-6)."""

    language_code: str
    sample_rate: Literal[8000, 16000] = 16000  # 8 kHz telephony is accepted without upsampling (D-STT-5)
    stream_type: str = "fast"
    keyterms: tuple[str, ...] = ()  # domain words the recogniser should favour


@dataclass(frozen=True)
class SttPartial:
    """Whole live line so far (D-STT-1): replace, never append."""

    utterance_id: int
    text: str


@dataclass(frozen=True)
class SttFinal:
    """The provider's final text for an utterance; it is authoritative over the partials."""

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
    """One STT connection as the relay sees it: begin, stream audio, end, read events, close."""

    closed: bool

    async def begin_utterance(self) -> None: ...
    async def send_audio(self, pcm: bytes) -> None: ...
    async def end_utterance(self) -> None: ...
    def events(self) -> AsyncIterator[SttEvent]: ...
    async def close(self) -> None: ...


SttFactory = Callable[[SttConfig], Awaitable[SttSession]]


@dataclass(frozen=True)
class TtsConfig:
    """Voice settings for one TTS connection; one agent has one voice (see `tts_config_for`)."""

    model: str
    speaker: str
    language_code: str
    sample_rate: int
    pace: float | None = None
    pitch: float | None = None
    loudness: float | None = None


@dataclass(frozen=True)
class TtsAudio:
    """A chunk of raw 16-bit PCM audio for the speaker."""

    pcm: bytes


@dataclass(frozen=True)
class TtsSegmentDone:
    """The provider has sent everything for one flushed sentence (its completion event, D-TTS-6)."""

    pass


@dataclass(frozen=True)
class TtsFailed:
    """The pending sentences will never be voiced; `reason` is a code or class name, never provider text."""

    reason: str


TtsEvent = TtsAudio | TtsSegmentDone | TtsFailed

MAX_TTS_CHARS = 500


class TtsSession(Protocol):
    """One TTS connection for one agent's voice: send sentences, read audio, close."""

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
    """The voice settings to speak with for `agent`, in the caller's language."""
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
