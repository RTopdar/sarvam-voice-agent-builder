"""Voice call WebSocket: first-message auth, then audio frames in, JSON events and audio frames out.

Close codes: 1000 normal, 4400 first message not auth, 4401 bad/expired token, 4403 app not ready,
4408 auth timeout, 4413 frame too large, 4429 too many calls (or audio far faster than real time),
4000 max duration, 4001 idle, 1011 error.
Tokens and audio are never logged.
"""

import asyncio
import contextlib
import time
from dataclasses import dataclass, field

import structlog
from fastapi import APIRouter, WebSocket
from pydantic import ValidationError

from vap.api.deps import InvalidCredentials, authenticate_access_token
from vap.core.config import Settings
from vap.models import User
from vap.repositories import users as users_repo
from vap.runtime.call_session import CallSession
from vap.runtime.events import AuthExpiring, ErrorEv, ServerEvent
from vap.runtime.pipeline import CallState, TurnDeps
from vap.runtime.tracing import CallTracer
from vap.schemas.ws import AuthMsg, AuthRefreshMsg, EndMsg, client_msg_adapter
from vap.services.call_service import AppNotReady, start_call
from vap.voice.audio_in import AudioIn
from vap.voice.protocols import SttConfig
from vap.voice.vad import SAMPLE_RATE, SpeechProb, VadConfig, VadGate, silero_prob

log = structlog.get_logger()
router = APIRouter()

REASON_CODES = {
    "client_end": 1000, "max_duration": 4000, "idle": 4001, "auth_expired": 4401, "server_error": 1011,
}  # fmt: skip
Outcome = tuple[int, str]  # (close code, ended reason)
AUDIO_BYTES_PER_S = SAMPLE_RATE * 2
# how far caller audio may run ahead of the clock: room for network stalls followed by a burst
AUDIO_AHEAD_S = 3.0


@dataclass
class _Auth:
    user_id: object
    exp: float
    changed: asyncio.Event = field(default_factory=asyncio.Event)
    warned_exp: float = 0.0


class _Closing(Exception):  # noqa: N818
    """Raised inside the handler to close the socket with a given close code."""
    def __init__(self, code: int) -> None:
        self.code = code


async def _close(ws: WebSocket, code: int) -> None:
    with contextlib.suppress(Exception):  # the client may already be gone
        await ws.close(code)


async def _read_auth(ws: WebSocket, settings: Settings) -> AuthMsg:
    try:
        async with asyncio.timeout(settings.voice_auth_timeout_s):
            msg = await ws.receive()
    except TimeoutError:
        raise _Closing(4408) from None
    text = msg.get("text")
    if text is None:
        raise _Closing(4400)
    if len(text.encode()) > settings.voice_max_frame_bytes:
        raise _Closing(4413)
    try:
        parsed = client_msg_adapter.validate_json(text)
    except ValidationError:
        raise _Closing(4400) from None
    if not isinstance(parsed, AuthMsg):
        raise _Closing(4400)
    return parsed


async def _authenticate(ws: WebSocket, msg: AuthMsg) -> tuple[User, float]:
    state = ws.app.state
    try:
        async with state.session_factory() as db:
            user, claims = await authenticate_access_token(db, state.settings, msg.token)
        return user, claims.exp
    except InvalidCredentials:
        raise _Closing(4401) from None


async def _refresh(ws: WebSocket, auth: _Auth, token: str) -> None:
    state = ws.app.state
    try:
        async with state.session_factory() as db:
            user, claims = await authenticate_access_token(db, state.settings, token)
        if user.id != auth.user_id:
            raise InvalidCredentials
        auth.exp = claims.exp
    except InvalidCredentials:
        await _send(ws, ErrorEv(code="auth_failed", message="Token refresh rejected"))
        return
    auth.changed.set()


async def _send(ws: WebSocket, ev: ServerEvent | bytes) -> None:
    if isinstance(ev, bytes):
        await ws.send_bytes(ev)
    else:
        await ws.send_text(ev.model_dump_json())


async def _receive_loop(ws: WebSocket, session: CallSession, auth: _Auth, settings: Settings) -> Outcome:
    started, received = time.monotonic(), 0
    while True:
        msg = await ws.receive()
        if msg["type"] == "websocket.disconnect":
            return 1000, "client_end"
        data, text = msg.get("bytes"), msg.get("text")
        if len(data if data is not None else (text or "").encode()) > settings.voice_max_frame_bytes:
            return 4413, "client_end"  # CallReason has no value for a client protocol fault
        if data is not None:
            received += len(data)
            if received / AUDIO_BYTES_PER_S > time.monotonic() - started + AUDIO_AHEAD_S:
                return 4429, "client_end"
            await session.on_audio(data)
            continue
        try:
            parsed = client_msg_adapter.validate_json(text or "")
        except ValidationError as exc:
            unknown = any(e["type"] == "union_tag_invalid" for e in exc.errors())
            await _send(ws, ErrorEv(
                code="unsupported" if unknown else "bad_message",
                message="Unsupported message type" if unknown else "Malformed message",
            ))  # fmt: skip
            continue
        if isinstance(parsed, EndMsg):
            return 1000, "client_end"
        if isinstance(parsed, AuthRefreshMsg):
            await _refresh(ws, auth, parsed.token)
        else:
            await _send(ws, ErrorEv(code="unsupported", message="Already authenticated"))


async def _still_active(ws: WebSocket, user_id: object) -> bool:
    try:
        async with ws.app.state.session_factory() as db:
            user = await users_repo.get_by_id(db, user_id)  # type: ignore[arg-type]
    except Exception as exc:  # noqa: BLE001  # a DB blip must not drop a live call
        log.warning("ws.recheck_failed", error=type(exc).__name__)
        return True
    return user is not None and user.is_active


async def _expiry_watch(ws: WebSocket, auth: _Auth, settings: Settings) -> Outcome:
    next_check = time.monotonic() + settings.auth_recheck_s
    while True:
        remaining = auth.exp - time.time()
        if remaining <= 0:
            return 4401, "auth_expired"
        if remaining > settings.auth_expiring_lead_s:
            wait = remaining - settings.auth_expiring_lead_s
        else:
            # warn once per token, not on every pass of the loop
            if auth.warned_exp != auth.exp:
                auth.warned_exp = auth.exp
                await _send(ws, AuthExpiring(expires_in_s=int(remaining)))
            wait = remaining
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(auth.changed.wait(), min(wait, max(next_check - time.monotonic(), 0)))
        auth.changed.clear()
        if time.monotonic() >= next_check:
            next_check = time.monotonic() + settings.auth_recheck_s
            if not await _still_active(ws, auth.user_id):
                return 4401, "auth_expired"


async def _session_closed(session: CallSession) -> Outcome:
    reason = await session.wait_closed()
    return REASON_CODES.get(reason, 1011), reason


def _build_session(ws: WebSocket, settings: Settings, call: CallState, prob: SpeechProb) -> CallSession:
    state = ws.app.state
    stt, tts, chat = state.providers
    tracer = CallTracer(state.langfuse, call.conversation_id, call.caller)
    deps = TurnDeps(state.session_factory, settings, chat, tts, tracer)
    call.session_start_at = deps.clock()
    vad_cfg = VadConfig(
        settings.vad_threshold, settings.vad_preroll_ms, settings.vad_hangover_ms, settings.vad_min_speech_ms
    )
    stt_cfg = SttConfig(call.caller.language, stream_type=settings.stt_stream_type)
    audio_in = AudioIn(VadGate(vad_cfg, prob), stt, stt_cfg, clock=deps.clock)

    async def send(ev: ServerEvent | bytes) -> None:
        await _send(ws, ev)

    return CallSession(deps, call, audio_in, send)


async def _run_call(ws: WebSocket, settings: Settings, user: User, msg: AuthMsg, exp: float) -> int:
    state = ws.app.state
    if state.providers is None:
        message = "Voice is not configured: set SARVAM_API_KEY and restart"
        await _send(ws, ErrorEv(code="internal", message=message))
        raise _Closing(1011)
    # loading the model reads from disk, so it runs off the loop; before start_call so a failure leaves no row
    prob = await asyncio.to_thread(silero_prob)
    try:
        async with state.session_factory() as db:
            call = await start_call(db, user, msg.app_id)
    except AppNotReady:
        raise _Closing(4403) from None
    structlog.contextvars.bind_contextvars(conversation_id=str(call.conversation_id), user_id=str(user.id))
    session = _build_session(ws, settings, call, prob)
    auth = _Auth(user.id, exp)
    tasks: list[asyncio.Task[Outcome]] = []
    code, reason = 1011, "server_error"
    try:
        await session.start()
        tasks = [
            asyncio.create_task(_receive_loop(ws, session, auth, settings)),
            asyncio.create_task(_expiry_watch(ws, auth, settings)),
            asyncio.create_task(_session_closed(session)),
        ]
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        code, reason = next(iter(done)).result()
    except Exception as exc:  # noqa: BLE001  # any failure ends the call cleanly, never crashes the socket
        log.error("ws.call_failed", error=type(exc).__name__)
        with contextlib.suppress(Exception):
            await _send(ws, ErrorEv(code="internal", message="The call failed"))
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await asyncio.shield(session.end(reason))
    return code


@router.websocket("/ws/conversations")
async def conversations_ws(ws: WebSocket) -> None:
    """Handle one voice call socket from accept to close. The first message must be auth. The close code
    tells the client why the call ended.
    """
    state = ws.app.state
    settings: Settings = state.settings
    structlog.contextvars.clear_contextvars()
    await ws.accept()
    code, preauth = 1011, True
    state.preauth_sockets += 1
    try:
        # only browsers send Origin; a request without it is let through
        origin = ws.headers.get("origin")
        if origin is not None and origin not in settings.ws_allowed_origins:
            raise _Closing(4403)
        if state.preauth_sockets > settings.voice_max_preauth_sockets:
            raise _Closing(4429)
        msg = await _read_auth(ws, settings)
        user, exp = await _authenticate(ws, msg)
        state.preauth_sockets -= 1
        preauth = False
        state.active_calls += 1  # only authenticated callers take a call slot
        state.user_calls[user.id] += 1
        try:
            if (
                state.active_calls > settings.voice_max_concurrent_calls
                or state.user_calls[user.id] > settings.voice_max_calls_per_user
            ):
                raise _Closing(4429)
            code = await _run_call(ws, settings, user, msg, exp)
        finally:
            state.active_calls -= 1
            state.user_calls[user.id] -= 1
            if not state.user_calls[user.id]:
                del state.user_calls[user.id]
    except _Closing as closing:
        code = closing.code
    except Exception as exc:  # noqa: BLE001
        log.error("ws.failed", error=type(exc).__name__)
    finally:
        if preauth:
            state.preauth_sockets -= 1
        await _close(ws, code)
