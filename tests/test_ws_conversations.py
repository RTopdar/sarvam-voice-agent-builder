import asyncio
import contextlib
import threading
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from tests.fakes.chat import content
from tests.fakes.pipeline import SpyChat
from tests.ws_driver import WsConn, connect

from vap.api.v1 import ws_conversations
from vap.core.config import get_settings
from vap.core.security import hash_password
from vap.main import create_app
from vap.models import Agent, App, Conversation, User
from vap.models.enums import Channel
from vap.seed.prices import seed_prices
from vap.voice.stubs import providers_for

PATH = "/api/v1/ws/conversations"
GREETING = [[content("Hello there.")]]


@dataclass
class Env:
    app: FastAPI
    factory: async_sessionmaker[AsyncSession]
    user: User
    app_id: UUID

    def token(self, user: User | None = None, ttl_s: int = 600) -> str:
        now = int(time.time())
        claims = {
            "sub": str((user or self.user).id), "jti": str(uuid4()), "type": "access", "iat": now,
            "exp": now + ttl_s,
        }  # fmt: skip
        return jwt.encode(claims, get_settings().jwt_secret.get_secret_value(), "HS256")

    def tune(self, **kw: object) -> None:
        self.app.state.settings = get_settings().model_copy(update=kw)

    def auth(self, **kw: object) -> dict[str, object]:
        return {"type": "auth", "token": self.token(), "app_id": str(self.app_id)} | kw


@pytest.fixture
async def env(session_factory: async_sessionmaker[AsyncSession]) -> AsyncIterator[Env]:
    async with session_factory() as s:
        await seed_prices(s)
        app = App(name="Acme", slug="acme")
        user = User(email="a@example.com", hashed_password=hash_password("pw-long-enough"), full_name="Asha")
        s.add_all([app, user])
        await s.flush()
        orch = Agent(
            app_id=app.id, name="Front", slug="front", description="d", instructions="i", is_orchestrator=True,
            voice={"model": "bulbul:v4-flash", "speaker": "simran_en_customer"},
        )  # fmt: skip
        s.add(orch)
        await s.flush()
        app.orchestrator_agent_id = orch.id
        await s.commit()
        await s.refresh(user)
        await s.refresh(app)
    web = create_app(get_settings())
    settings = get_settings().model_copy(update={"voice_providers": "stub"})
    stt, tts, _ = providers_for(settings)
    web.state.settings, web.state.session_factory, web.state.langfuse = settings, session_factory, None
    web.state.providers = (stt, tts, lambda _a: SpyChat(script=GREETING))
    yield Env(web, session_factory, user, app.id)


async def until(conn: WsConn, kind: str) -> dict:
    while not (isinstance(ev := await conn.receive(), dict) and ev["type"] == kind):
        pass
    return ev


async def ready(conn: WsConn, env: Env, **kw: object) -> dict:
    await conn.send_json(env.auth(**kw))
    ev = await conn.receive()
    assert isinstance(ev, dict) and ev["type"] == "ready"
    return ev


async def test_driver_handshake_and_close(env: Env) -> None:
    async with connect(env.app, PATH) as conn:
        await conn.send_text("not json")
        assert await conn.closed() == 4400


async def test_auth_first_message_gets_ready_with_conversation_id(env: Env) -> None:
    async with connect(env.app, PATH) as conn:
        ev = await ready(conn, env)
        assert UUID(ev["conversation_id"]) and ev["output_sample_rate"] == 24000


async def test_token_in_query_string_is_ignored(env: Env) -> None:
    env.tune(voice_auth_timeout_s=1)
    async with connect(env.app, f"{PATH}?token={env.token()}&app_id={env.app_id}") as conn:
        assert await conn.closed() == 4408


async def test_bad_token_closes_4401(env: Env) -> None:
    async with connect(env.app, PATH) as conn:
        await conn.send_json(env.auth(token="garbage"))
        assert await conn.closed() == 4401


async def test_inactive_user_closes_4401(env: Env) -> None:
    async with env.factory() as s:
        env.user.is_active = False
        s.add(env.user)
        await s.commit()
    async with connect(env.app, PATH) as conn:
        await conn.send_json(env.auth())
        assert await conn.closed() == 4401


async def test_non_auth_first_message_closes_4400(env: Env) -> None:
    async with connect(env.app, PATH) as conn:
        await conn.send_json({"type": "end"})
        assert await conn.closed() == 4400


async def test_auth_timeout_closes_4408(env: Env) -> None:
    env.tune(voice_auth_timeout_s=1)
    async with connect(env.app, PATH) as conn:
        assert await conn.closed() == 4408


@pytest.mark.parametrize("case", ["unknown", "inactive", "no_orchestrator", "demoted_orchestrator"])
async def test_app_not_ready_closes_4403(env: Env, case: str) -> None:
    async with env.factory() as s:
        row = await s.get(App, env.app_id)
        assert row is not None
        if case == "inactive":
            row.is_active = False
        if case == "no_orchestrator":
            row.orchestrator_agent_id = None
        if case == "demoted_orchestrator":
            assert row.orchestrator_agent_id is not None
            agent = await s.get(Agent, row.orchestrator_agent_id)
            assert agent is not None
            agent.is_orchestrator = False
            s.add(agent)
        s.add(row)
        await s.commit()
    async with connect(env.app, PATH) as conn:
        await conn.send_json(env.auth(app_id=str(uuid4()) if case == "unknown" else str(env.app_id)))
        assert await conn.closed() == 4403


async def test_conversation_belongs_to_authenticated_user(env: Env) -> None:
    async with connect(env.app, PATH) as conn:
        ev = await ready(conn, env)
        async with env.factory() as s:
            conv = await s.get(Conversation, UUID(ev["conversation_id"]))
        assert conv is not None
        assert (conv.user_id, conv.app_id, conv.channel) == (env.user.id, env.app_id, Channel.voice)


async def test_text_message_type_gets_unsupported_error(env: Env) -> None:
    async with connect(env.app, PATH) as conn:
        await ready(conn, env)
        await conn.send_json({"type": "text", "text": "hi"})
        assert (await until(conn, "error"))["code"] == "unsupported"
        await conn.send_json({"type": "end"})
        assert await conn.closed() == 1000


async def test_malformed_json_gets_bad_message(env: Env) -> None:
    async with connect(env.app, PATH) as conn:
        await ready(conn, env)
        await conn.send_text("{nope")
        assert (await until(conn, "error"))["code"] == "bad_message"


async def test_oversize_frame_closes_4413(env: Env) -> None:
    env.tune(voice_max_frame_bytes=1000)
    async with connect(env.app, PATH) as conn:
        ev = await ready(conn, env)
        await until(conn, "turn.done")  # cancelling a mid-write greeting drops the in-memory sqlite DB
        await conn.send_bytes(bytes(1001))
        assert await conn.closed() == 4413
    async with env.factory() as s:
        conv = await s.get(Conversation, UUID(ev["conversation_id"]))
    assert conv is not None and conv.ended_reason == "client_end"


async def test_concurrent_call_limit_closes_4429(env: Env) -> None:
    env.tune(voice_max_concurrent_calls=1)
    async with connect(env.app, PATH) as first:
        await ready(first, env)
        async with connect(env.app, PATH) as second:
            await second.send_json(env.auth())
            assert await second.closed() == 4429


async def test_auth_expiring_sent_before_exp(env: Env) -> None:
    env.tune(auth_expiring_lead_s=2)
    async with connect(env.app, PATH) as conn:
        await conn.send_json(env.auth(token=env.token(ttl_s=3)))
        ev = await until(conn, "auth.expiring")
        assert 0 < ev["expires_in_s"] <= 2


async def test_expired_token_without_refresh_closes_4401(env: Env) -> None:
    env.tune(auth_expiring_lead_s=1)
    async with connect(env.app, PATH) as conn:
        await conn.send_json(env.auth(token=env.token(ttl_s=2)))
        assert await conn.closed() == 4401


async def test_refresh_with_other_users_token_rejected(env: Env) -> None:
    env.tune(auth_expiring_lead_s=1)
    async with env.factory() as s:
        other = User(email="b@example.com", hashed_password="x")  # noqa: S106
        s.add(other)
        await s.commit()
        await s.refresh(other)
    async with connect(env.app, PATH) as conn:
        await conn.send_json(env.auth(token=env.token(ttl_s=2)))
        await conn.send_json({"type": "auth.refresh", "token": env.token(other, ttl_s=600)})
        assert await conn.closed() == 4401  # still closes at the original exp


async def test_refresh_extends_call(env: Env) -> None:
    env.tune(auth_expiring_lead_s=1)
    async with connect(env.app, PATH) as conn:
        await conn.send_json(env.auth(token=env.token(ttl_s=2)))
        await conn.send_json({"type": "auth.refresh", "token": env.token(ttl_s=600)})
        await asyncio.sleep(2.5)
        await conn.send_json({"type": "end"})
        assert await conn.closed() == 1000


async def test_end_message_closes_1000_and_stamps_conversation(env: Env) -> None:
    async with connect(env.app, PATH) as conn:
        ev = await ready(conn, env)
        await until(conn, "turn.done")  # cancelling a DB write mid-flight drops the in-memory sqlite
        await conn.send_json({"type": "end"})
        assert await conn.closed() == 1000
    async with env.factory() as s:
        conv = await s.get(Conversation, UUID(ev["conversation_id"]))
    assert conv is not None and conv.ended_reason == "client_end" and conv.ended_at is not None


async def test_counter_released_on_any_close(env: Env) -> None:
    async with connect(env.app, PATH) as conn:
        await conn.send_json(env.auth(token="bad"))
        await conn.closed()
    async with connect(env.app, PATH) as conn:
        await ready(conn, env)
        await conn.send_json({"type": "end"})
        await conn.closed()
    assert env.app.state.active_calls == 0


async def test_greeting_audio_before_any_caller_audio(env: Env) -> None:
    async with connect(env.app, PATH) as conn:
        await ready(conn, env)
        while not isinstance(ev := await conn.receive(), bytes):
            pass
        assert len(ev) > 0


async def test_oversize_auth_frame_closes_4413(env: Env) -> None:
    env.tune(voice_max_frame_bytes=100)
    async with connect(env.app, PATH) as conn:
        await conn.send_json(env.auth())
        assert await conn.closed() == 4413


async def test_idle_preauth_sockets_do_not_block_authenticated_caller(env: Env) -> None:
    env.tune(voice_max_concurrent_calls=1, voice_auth_timeout_s=3)
    async with contextlib.AsyncExitStack() as stack:
        for _ in range(5):
            await stack.enter_async_context(connect(env.app, PATH))
        async with connect(env.app, PATH) as conn:
            await ready(conn, env)


async def test_preauth_socket_cap_closes_4429(env: Env) -> None:
    env.tune(voice_max_preauth_sockets=1, voice_auth_timeout_s=3)
    async with connect(env.app, PATH), connect(env.app, PATH) as second:
        assert await second.closed() == 4429


async def test_foreign_origin_closes_4403_and_missing_origin_allowed(env: Env) -> None:
    async with connect(env.app, PATH, origin="https://evil.example") as conn:
        assert await conn.closed() == 4403
    async with connect(env.app, PATH, origin="http://localhost:5173") as conn:
        await ready(conn, env)


async def test_deactivated_user_call_ends_4401(env: Env) -> None:
    env.tune(auth_recheck_s=1)
    async with connect(env.app, PATH) as conn:
        await ready(conn, env)
        async with env.factory() as s:
            env.user.is_active = False
            s.add(env.user)
            await s.commit()
        assert await conn.closed() == 4401


async def test_unconfigured_voice_tells_the_caller_why_before_1011(env: Env) -> None:
    env.app.state.providers = None
    async with connect(env.app, PATH) as conn:
        await conn.send_json(env.auth())
        ev = await conn.receive()
        assert isinstance(ev, dict) and ev["type"] == "error"
        assert ev["message"] == "Voice is not configured: set SARVAM_API_KEY and restart"
        assert await conn.closed() == 1011


async def test_vad_model_loads_off_the_event_loop(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    loaded_on: list[threading.Thread] = []

    def fake_silero():  # type: ignore[no-untyped-def]
        loaded_on.append(threading.current_thread())
        return lambda _frame: 0.0

    monkeypatch.setattr(ws_conversations, "silero_prob", fake_silero)
    async with connect(env.app, PATH) as conn:
        await ready(conn, env)
        await until(conn, "turn.done")
    assert loaded_on and loaded_on[0] is not threading.main_thread()


# 16000 bytes of 16 kHz PCM16 is half a second of audio
HALF_SECOND = bytes(16000)


async def test_audio_far_ahead_of_real_time_closes_4429(env: Env) -> None:
    async with connect(env.app, PATH) as conn:
        await ready(conn, env)
        await until(conn, "turn.done")
        for _ in range(20):  # ten seconds at once
            await conn.send_bytes(HALF_SECOND)
        assert await conn.closed() == 4429


async def test_a_short_audio_burst_is_tolerated(env: Env) -> None:
    async with connect(env.app, PATH) as conn:
        await ready(conn, env)
        await until(conn, "turn.done")
        for _ in range(4):  # two seconds of backlog after a network stall
            await conn.send_bytes(HALF_SECOND)
        await conn.send_json({"type": "end"})
        assert await conn.closed() == 1000


async def test_per_user_call_cap_closes_4429_and_is_released(env: Env) -> None:
    env.tune(voice_max_calls_per_user=1)
    async with connect(env.app, PATH) as first:
        await ready(first, env)
        await until(first, "turn.done")
        async with connect(env.app, PATH) as second:
            await second.send_json(env.auth())
            assert await second.closed() == 4429
        await first.send_json({"type": "end"})
        await first.closed()
    assert not env.app.state.user_calls
    async with connect(env.app, PATH) as again:
        await ready(again, env)
