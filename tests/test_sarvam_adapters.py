import asyncio
import base64
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from pydantic import SecretStr
from sarvamai.core.api_error import ApiError
from sarvamai.types import (
    RealtimeSessionEnd,
    RealtimeTranscriptFinal,
    RealtimeTranscriptPartial,
)
from tenacity import wait_none

from vap.core.config import Settings
from vap.models.agent import Agent
from vap.voice.connect_retry import open_socket
from vap.voice.protocols import (
    SttClosed,
    SttConfig,
    SttFinal,
    SttPartial,
    TtsAudio,
    TtsConfig,
    TtsFailed,
    TtsSegmentDone,
    tts_config_for,
)
from vap.voice.sarvam_stt import SarvamSttSession
from vap.voice.sarvam_tts import SarvamTtsSession, sarvam_tts_factory
from vap.voice.stubs import StubStt, StubTts, providers_for


class FakeSttSocket:
    def __init__(self, inbound: list[Any]) -> None:
        self.inbound: asyncio.Queue[Any] = asyncio.Queue()
        for item in inbound:
            self.inbound.put_nowait(item)
        self.sent: list[tuple[str, Any]] = []

    async def recv(self) -> Any:
        item = await self.inbound.get()
        if isinstance(item, Exception):
            raise item
        return item

    def __getattr__(self, name: str) -> Any:
        async def send(msg: Any = None) -> None:
            self.sent.append((name, msg))

        return send


def stt_session(ws: FakeSttSocket, cfg: SttConfig | None = None) -> SarvamSttSession:
    connects: list[SttConfig] = []

    @asynccontextmanager
    async def connect(c: SttConfig):
        connects.append(c)
        yield ws

    s = SarvamSttSession(cfg or SttConfig("en-IN"), connect)
    s.connects = connects  # type: ignore[attr-defined]
    return s


async def take(session: Any, n: int) -> list[Any]:
    out: list[Any] = []
    async with asyncio.timeout(2):
        async for ev in (session.audio() if hasattr(session, "audio") else session.events()):
            out.append(ev)
            if len(out) == n:
                break
    return out


async def test_stt_adapter_maps_partial_and_final():
    ws = FakeSttSocket(
        [
            RealtimeTranscriptPartial(utterance_idx=0, text="my acc"),
            RealtimeTranscriptPartial(utterance_idx=0, text="my account"),
            RealtimeTranscriptFinal(utterance_idx=0, text="My account.", language="en-IN"),
        ]
    )
    s = stt_session(ws)
    await s.begin_utterance()
    got = await take(s, 3)
    assert got == [SttPartial(0, "my acc"), SttPartial(0, "my account"), SttFinal(0, "My account.", "en-IN")]
    await s.close()


async def test_stt_adapter_sends_base64_pcm_and_manual_markers():
    ws = FakeSttSocket([])
    s = stt_session(ws)
    pcm = bytes(range(256)) * 100  # 25600 bytes, above the 16000-byte frame cap
    await s.begin_utterance()
    await s.send_audio(pcm)
    await s.end_utterance()
    names = [n for n, _ in ws.sent]
    assert names[0] == "send_realtime_speech_start" and names[-1] == "send_realtime_speech_end"
    frames = [m.audio for n, m in ws.sent if n == "send_realtime_audio_input"]
    assert len(frames) == 2 and all(len(base64.b64decode(f)) <= 16000 for f in frames)
    assert b"".join(base64.b64decode(f) for f in frames) == pcm
    await s.close()


async def test_stt_adapter_session_end_reports_billed_seconds():
    ws = FakeSttSocket([RealtimeSessionEnd(request_id="r", audio_duration_s=5.72)])  # socket stays open after session.end
    s = stt_session(ws)
    await s.begin_utterance()
    assert await take(s, 1) == [SttClosed(5.72, None)]
    await s.close()


async def test_stt_adapter_reconnects_lazily_with_continuing_utterance_ids():
    ws = FakeSttSocket([RealtimeTranscriptFinal(utterance_idx=0, text="one"), ConnectionError()])
    s = stt_session(ws)
    await s.begin_utterance()
    first = await take(s, 2)
    assert first[1] == SttClosed(None, "ConnectionError")
    ws.inbound.put_nowait(RealtimeTranscriptFinal(utterance_idx=0, text="two"))
    await s.begin_utterance()
    assert (await take(s, 1))[0] == SttFinal(1, "two", None)
    assert len(s.connects) == 2  # type: ignore[attr-defined]
    await s.close()


class FakeTtsSocket:
    def __init__(self) -> None:
        self.sent: list[tuple[str, Any]] = []
        self.inbound: asyncio.Queue[Any] = asyncio.Queue()

    async def configure(self, **kw: Any) -> None:
        self.sent.append(("configure", kw))

    async def convert(self, text: str) -> None:
        self.sent.append(("convert", text))
        pcm = base64.b64encode(b"\x01\x02" * 4).decode()
        await self.inbound.put(SimpleNamespace(type="audio", data=SimpleNamespace(audio=pcm)))

    async def flush(self) -> None:
        self.sent.append(("flush", None))
        await self.inbound.put(SimpleNamespace(type="event", data=SimpleNamespace(event_type="final")))

    async def ping(self) -> None:
        self.sent.append(("ping", None))

    async def recv(self) -> Any:
        return await self.inbound.get()


CFG = TtsConfig("bulbul:v4-flash", "simran_en_customer", "en-IN", 24000, pace=1.1)


def tts_session(sockets: list[FakeTtsSocket]) -> SarvamTtsSession:
    @asynccontextmanager
    async def connect(cfg: TtsConfig):
        ws = FakeTtsSocket()
        sockets.append(ws)
        yield ws

    return SarvamTtsSession(CFG, connect)


async def test_tts_adapter_configures_codec_rate_and_speaker():
    sockets: list[FakeTtsSocket] = []
    s = tts_session(sockets)
    await s.speak("Hello there.")
    cfg = dict(sockets[0].sent[0][1])
    assert cfg["output_audio_codec"] == "linear16" and cfg["speech_sample_rate"] == 24000
    assert cfg["speaker"] == "simran_en_customer" and cfg["target_language_code"] == "en-IN"
    assert cfg["pace"] == 1.1 and "pitch" not in cfg
    await s.close()


async def test_tts_adapter_rejects_500_chars():
    s = tts_session([])
    with pytest.raises(ValueError, match="500"):
        await s.speak("a" * 500)
    await s.close()


async def test_tts_adapter_decodes_audio_and_completion_event():
    sockets: list[FakeTtsSocket] = []
    s = tts_session(sockets)
    await s.speak("Hi.")
    got = await take(s, 2)
    assert got == [TtsAudio(b"\x01\x02" * 4), TtsSegmentDone()]
    assert [n for n, _ in sockets[0].sent][-2:] == ["convert", "flush"]
    await s.close()


async def test_tts_reconfigure_opens_a_fresh_socket_and_drops_stale_audio():
    sockets: list[FakeTtsSocket] = []
    s = tts_session(sockets)
    await s.speak("Hi.")
    await s.reconfigure(TtsConfig("bulbul:v4-flash", "aparna_hi_customer", "hi-IN", 24000))
    await s.speak("Namaste.")
    assert len(sockets) == 2
    assert sockets[1].sent[0][1]["speaker"] == "aparna_hi_customer"
    await s.close()


def test_stub_providers_selected_by_setting():
    base = {"database_url": "sqlite://", "jwt_secret": SecretStr("x" * 40)}
    stt, tts, chat = providers_for(Settings(**base, voice_providers="stub"))  # type: ignore[arg-type]
    agent = Agent(app_id=uuid4(), name="a", slug="a", description="d", instructions="i")
    assert chat(agent).__class__.__name__ == "EchoChatModel"
    assert callable(stt) and callable(tts)
    with pytest.raises(ValueError, match="SARVAM_API_KEY"):
        providers_for(Settings(**base, voice_providers="sarvam", sarvam_api_key=None))  # type: ignore[arg-type]
    assert tts_config_for(agent, "en-IN", 24000).speaker == "simran_en_customer"


async def test_stub_stt_and_tts_behaviour():
    stt_f, tts_f, _ = providers_for(
        Settings(database_url="sqlite://", jwt_secret=SecretStr("x" * 40), voice_providers="stub")  # type: ignore[arg-type]
    )
    stt = await stt_f(SttConfig("en-IN"))
    assert isinstance(stt, StubStt)
    await stt.begin_utterance()
    await stt.send_audio(b"\0" * 320)
    await stt.end_utterance()
    assert await take(stt, 2) == [SttPartial(0, "stub"), SttFinal(0, "stub transcript", None)]
    tts = await tts_f(CFG)
    assert isinstance(tts, StubTts)
    await tts.speak("abc")
    got = await take(tts, 2)
    assert got == [TtsAudio(bytes(3 * 240 * 2)), TtsSegmentDone()]  # 10 ms/char at 24 kHz
    assert tts.spoken == [("simran_en_customer", "abc")]


class _Socket(FakeTtsSocket):
    """TTS socket with failure knobs for hang regressions."""

    ping_raises = False
    error_after_flush = False
    swallow_cancel = False
    die_after_flush = False

    async def ping(self) -> None:
        if self.ping_raises:
            raise ConnectionError

    async def flush(self) -> None:
        if self.die_after_flush:
            await self.inbound.put(ConnectionResetError())
            return
        if self.error_after_flush:
            self.sent.append(("flush", None))
            err = SimpleNamespace(type="error", data=SimpleNamespace(code="bad", message="secret text"))
            await self.inbound.put(err)
            return
        await super().flush()

    async def recv(self) -> Any:
        try:
            item = await self.inbound.get()
            if isinstance(item, Exception):
                raise item
            return item
        except asyncio.CancelledError:
            if self.swallow_cancel:
                await asyncio.sleep(10)
            raise


def knob_session(**knobs: Any) -> tuple[SarvamTtsSession, list[_Socket]]:
    sockets: list[_Socket] = []

    @asynccontextmanager
    async def connect(cfg: TtsConfig):
        ws = _Socket()
        for k, v in knobs.items():
            setattr(ws, k, v)
        sockets.append(ws)
        yield ws

    return SarvamTtsSession(CFG, connect), sockets


async def test_tts_close_survives_failed_keepalive_and_ends_audio(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("vap.voice.sarvam_tts.KEEPALIVE_S", 0.01)
    s, _ = knob_session(ping_raises=True)
    await s.speak("Hi.")
    await asyncio.sleep(0.05)
    await s.close()
    async with asyncio.timeout(2):
        assert [ev async for ev in s.audio()][-1:] == [TtsSegmentDone()]


async def test_tts_provider_error_message_fails_the_segment():
    s, _ = knob_session(error_after_flush=True)
    await s.speak("Hi.")
    assert (await take(s, 2))[-1] == TtsFailed("bad")
    await s.close()


async def test_tts_socket_death_with_a_pending_sentence_fails_it():
    s, _ = knob_session(die_after_flush=True)
    await s.speak("Hi.")
    assert (await take(s, 2))[-1] == TtsFailed("ConnectionResetError")
    await s.close()


def flaky_connect(socket: Any, *failures: Exception) -> tuple[Any, list[int]]:
    attempts: list[int] = []
    queued = list(failures)

    @asynccontextmanager
    async def connect(_cfg: Any):
        attempts.append(1)
        if queued:
            raise queued.pop(0)
        yield socket

    return connect, attempts


@pytest.fixture
def no_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(open_socket.retry, "wait", wait_none())  # type: ignore[attr-defined]


@pytest.mark.usefixtures("no_backoff")
async def test_tts_connect_is_retried_and_the_sentence_sent_once():
    ws = FakeTtsSocket()
    connect, attempts = flaky_connect(ws, ConnectionError(), ApiError(status_code=503))
    s = SarvamTtsSession(CFG, connect)
    await s.speak("Hi.")
    assert len(attempts) == 3 and [t for n, t in ws.sent if n == "convert"] == ["Hi."]
    await s.close()


@pytest.mark.usefixtures("no_backoff")
async def test_connect_retry_gives_up_after_three_attempts_and_skips_auth_errors():
    connect, attempts = flaky_connect(FakeTtsSocket(), *[ConnectionError()] * 5)
    with pytest.raises(ConnectionError):
        await SarvamTtsSession(CFG, connect).speak("Hi.")
    assert len(attempts) == 3
    connect, attempts = flaky_connect(FakeTtsSocket(), ApiError(status_code=403))
    with pytest.raises(ApiError):
        await SarvamTtsSession(CFG, connect).speak("Hi.")
    assert len(attempts) == 1


@pytest.mark.usefixtures("no_backoff")
async def test_stt_connect_is_retried():
    connect, attempts = flaky_connect(FakeSttSocket([]), TimeoutError())
    s = SarvamSttSession(SttConfig("en-IN"), connect)
    await s.begin_utterance()
    assert len(attempts) == 2
    await s.close()


async def test_tts_reconfigure_ends_running_audio_iterator():
    s, _ = knob_session()
    consumer = asyncio.create_task(take(s, 99))
    await asyncio.sleep(0.01)
    await s.reconfigure(CFG)
    async with asyncio.timeout(2):
        assert await consumer == []
    await s.close()


async def test_tts_failed_convert_does_not_leave_a_pending_segment():
    s, sockets = knob_session()
    await s.speak("ok.")
    sockets[0].convert = None  # type: ignore[assignment]
    with pytest.raises(TypeError):
        await s.speak("boom.")
    assert s._pending == 1  # only the first sentence is still outstanding
    await s.close()


async def test_tts_close_does_not_swallow_caller_cancellation():
    s, _ = knob_session(swallow_cancel=True)
    await s.speak("Hi.")
    await asyncio.sleep(0.01)
    closing = asyncio.create_task(s.close())
    await asyncio.sleep(0.05)
    closing.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(closing, 1)


async def test_stt_fatal_error_message_closes_the_connection():
    err = SimpleNamespace(event="error", code="invalid_subscription_key", is_fatal=True, message="x")
    s = stt_session(FakeSttSocket([err]))
    await s.begin_utterance()
    assert await take(s, 1) == [SttClosed(None, "invalid_subscription_key")]
    await s.close()


async def test_stub_tts_reconfigure_ends_running_audio_iterator():
    tts = StubTts(CFG)
    consumer = asyncio.create_task(take(tts, 99))
    await asyncio.sleep(0.01)
    await tts.reconfigure(CFG)
    async with asyncio.timeout(2):
        assert await consumer == []


async def test_tts_factory_connects_ahead_of_the_first_sentence():
    ws = FakeTtsSocket()
    connect, attempts = flaky_connect(ws)
    s = await sarvam_tts_factory(SecretStr("k"), connect)(CFG)
    await asyncio.sleep(0.01)
    assert len(attempts) == 1 and [n for n, _ in ws.sent] == ["configure"]
    await s.speak("Hi.")
    assert len(attempts) == 1
    await s.close()


@pytest.mark.parametrize("stop", ["close", "reconfigure"])
async def test_tts_stopping_mid_prewarm_cancels_the_old_connect(stop: str):
    cancelled, opened = asyncio.Event(), []

    @asynccontextmanager
    async def connect(cfg: TtsConfig):
        if not cancelled.is_set():
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled.set()
                raise
        opened.append(cfg.speaker)
        yield FakeTtsSocket()

    s = await sarvam_tts_factory(SecretStr("k"), connect)(CFG)
    await asyncio.sleep(0.01)
    async with asyncio.timeout(2):
        if stop == "close":
            await s.close()
        else:
            await s.reconfigure(TtsConfig("bulbul:v4-flash", "aparna_hi_customer", "hi-IN", 24000))
            await s.speak("Namaste.")
            await s.close()
    assert cancelled.is_set() and opened == ([] if stop == "close" else ["aparna_hi_customer"])


@pytest.mark.usefixtures("no_backoff")
async def test_tts_failed_prewarm_surfaces_at_the_first_sentence():
    connect, attempts = flaky_connect(FakeTtsSocket(), *[ConnectionError()] * 3)
    s = await sarvam_tts_factory(SecretStr("k"), connect)(CFG)
    await asyncio.sleep(0.01)
    with pytest.raises(ConnectionError):
        await s.speak("Hi.")
    assert len(attempts) == 3
    await s.close()
