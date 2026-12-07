"""Offline providers for dev and tests (VOICE_PROVIDERS=stub): no network, no spend."""

import asyncio
from collections.abc import AsyncIterator, Callable, Sequence
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from vap.core.config import Settings
from vap.models.agent import Agent
from vap.voice.protocols import (
    MAX_TTS_CHARS,
    SttConfig,
    SttEvent,
    SttFactory,
    SttFinal,
    SttPartial,
    SttSession,
    TtsAudio,
    TtsConfig,
    TtsEvent,
    TtsFactory,
    TtsSegmentDone,
    TtsSession,
)

ChatModelFactory = Callable[[Agent], BaseChatModel]

# fake audio length: 10 ms of silence per character of text
MS_PER_CHAR = 10


class StubStt:
    """Fake STT: a partial "stub" per audio chunk, and the final "stub transcript" when the utterance ends."""

    def __init__(self, cfg: SttConfig) -> None:
        self.cfg, self.closed = cfg, False
        self._queue: asyncio.Queue[SttEvent | None] = asyncio.Queue()
        self._utterance = -1

    async def begin_utterance(self) -> None:
        self._utterance += 1

    async def send_audio(self, pcm: bytes) -> None:
        self._queue.put_nowait(SttPartial(self._utterance, "stub"))

    async def end_utterance(self) -> None:
        self._queue.put_nowait(SttFinal(self._utterance, "stub transcript", None))

    async def events(self) -> AsyncIterator[SttEvent]:
        while (ev := await self._queue.get()) is not None:
            yield ev

    async def close(self) -> None:
        self.closed = True
        self._queue.put_nowait(None)


class StubTts:
    """Fake TTS: each sentence yields silent PCM sized to its length, and `spoken` records what was said."""

    def __init__(self, cfg: TtsConfig) -> None:
        self.cfg = cfg
        self.spoken: list[tuple[str, str]] = []
        self._queue: asyncio.Queue[TtsEvent | None] = asyncio.Queue()

    async def speak(self, text: str) -> None:
        if len(text) >= MAX_TTS_CHARS:
            raise ValueError(f"tts text must be under {MAX_TTS_CHARS} chars, got {len(text)}")
        self.spoken.append((self.cfg.speaker, text))
        samples = self.cfg.sample_rate * MS_PER_CHAR * len(text) // 1000
        self._queue.put_nowait(TtsAudio(bytes(2 * samples)))
        self._queue.put_nowait(TtsSegmentDone())

    async def reconfigure(self, cfg: TtsConfig) -> None:
        self.cfg = cfg
        self._queue.put_nowait(None)
        self._queue = asyncio.Queue()

    async def audio(self) -> AsyncIterator[TtsEvent]:
        queue = self._queue
        while (ev := await queue.get()) is not None:
            yield ev

    async def close(self) -> None:
        self._queue.put_nowait(None)


class EchoChatModel(BaseChatModel):
    """Replies with the last human message; ignores tools."""

    @property
    def _llm_type(self) -> str:
        return "echo"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "EchoChatModel":  # noqa: ARG002
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,  # noqa: ARG002
        run_manager: CallbackManagerForLLMRun | None = None,  # noqa: ARG002
        **kwargs: Any,  # noqa: ARG002
    ) -> ChatResult:
        last = next((m.text for m in reversed(messages) if isinstance(m, HumanMessage)), "")
        return ChatResult(generations=[ChatGeneration(message=AIMessage(f"You said: {last}"))])


async def _stub_stt(cfg: SttConfig) -> SttSession:
    return StubStt(cfg)


async def _stub_tts(cfg: TtsConfig) -> TtsSession:
    return StubTts(cfg)


def providers_for(settings: Settings) -> tuple[SttFactory, TtsFactory, ChatModelFactory]:
    """The STT, TTS and chat factories for this process: stubs in `stub` mode, Sarvam otherwise."""
    if settings.voice_providers == "stub":
        return _stub_stt, _stub_tts, lambda _agent: EchoChatModel()
    key = settings.sarvam_api_key
    if key is None or not key.get_secret_value():
        raise ValueError("VOICE_PROVIDERS=sarvam needs SARVAM_API_KEY")
    from langchain_sarvam import ChatSarvam

    from vap.runtime.llm_turn import make_chat_model
    from vap.voice.sarvam_stt import sarvam_stt_factory
    from vap.voice.sarvam_tts import sarvam_tts_factory

    # one client pair for every pass: building them blocks the loop and loses HTTP keep-alive
    shared = ChatSarvam(api_key=key)

    def chat(agent: Agent) -> BaseChatModel:
        return make_chat_model(agent, key, client=shared.client, async_client=shared.async_client)

    return sarvam_stt_factory(key), sarvam_tts_factory(key), chat
