"""A whole stub-provider call through the real WS handler, real Silero VAD and SQLite."""

import asyncio
import json
import wave
from collections.abc import AsyncIterator
from pathlib import Path
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import LargeBinary
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlmodel import SQLModel, col, select
from tests.fakes.chat import content, tool_calls, usage
from tests.fakes.pipeline import CALLER_NAME, TRANSFER_ARGS, FakeLangfuse, SpyChat
from tests.test_ws_conversations import PATH, Env, until
from tests.ws_driver import WsConn, connect

from vap.api.v1 import ws_conversations
from vap.core.config import get_settings
from vap.core.security import hash_password
from vap.main import create_app
from vap.models import Agent, App, LatencySample, User
from vap.models.enums import SampleSource, Stage
from vap.seed.prices import seed_prices
from vap.voice.stubs import providers_for
from vap.voice.vad import FRAME_BYTES

FIXTURE = Path(__file__).parent / "fixtures" / "audio" / "hi_greeting_16k.wav"
SILENCE_FRAMES = 35  # past the 700 ms hangover
EOS_RECORDED = True
CONFIRM = "As per the info I received, you want a refund for order 77, am I correct? " * 3


@pytest.fixture
async def call(
    session_factory: async_sessionmaker[AsyncSession], monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[Env, dict[str, SpyChat], FakeLangfuse]]:
    monkeypatch.setattr(ws_conversations, "AUDIO_AHEAD_S", 600.0)  # this test streams audio instantly
    async with session_factory() as s:
        await seed_prices(s)
        app = App(name="Acme", slug="acme")
        user = User(email="a@example.com", hashed_password=hash_password("pw-long-enough"), full_name=CALLER_NAME)
        s.add_all([app, user])
        await s.flush()
        for slug, speaker, orch in (("front", "simran_en_customer", True), ("billing", "simran_en_customer", False)):
            agent = Agent(
                app_id=app.id, name=slug.title(), slug=slug, description="d", instructions="i",
                is_orchestrator=orch, voice={"model": "bulbul:v4-flash", "speaker": speaker},
            )  # fmt: skip
            s.add(agent)
            await s.flush()
            if orch:
                app.orchestrator_agent_id = agent.id
        await s.commit()
        await s.refresh(user)
        await s.refresh(app)
    chats = {
        "front": SpyChat(script=[[content("Hello there.")], [tool_calls(("c1", "transfer_to", TRANSFER_ARGS)), usage(20, 5)]]),
        "billing": SpyChat(script=[[content(CONFIRM), usage(30, 10)]]),
    }  # fmt: skip
    web, langfuse = create_app(get_settings()), FakeLangfuse()
    settings = get_settings().model_copy(update={"voice_providers": "stub"})
    stt, tts, _ = providers_for(settings)
    web.state.settings, web.state.session_factory, web.state.langfuse = settings, session_factory, langfuse
    web.state.providers = (stt, tts, lambda agent: chats[agent.slug])
    yield Env(web, session_factory, user, app.id), chats, langfuse


async def speak(conn: WsConn, *, then_silence: bool = True) -> None:
    with wave.open(str(FIXTURE)) as w:
        pcm = w.readframes(w.getnframes())
    for i in range(0, len(pcm) - FRAME_BYTES + 1, FRAME_BYTES):
        await conn.send_bytes(pcm[i : i + FRAME_BYTES])
        await asyncio.sleep(0)  # instant pacing, but let the server tasks run
    if then_silence:
        for _ in range(SILENCE_FRAMES):
            await conn.send_bytes(bytes(FRAME_BYTES))
            await asyncio.sleep(0)


async def seen_until(conn: WsConn, kind: str) -> list[str]:
    """Event types (bytes shown as 'audio') up to and including the first `kind`."""
    seen: list[str] = []
    while True:
        ev = await conn.receive()
        seen.append("audio" if isinstance(ev, bytes) else ev["type"])
        if seen[-1] == kind:
            return seen


def in_order(seen: list[str], expected: list[str]) -> bool:
    it = iter(seen)
    return all(kind in it for kind in expected)


async def test_full_call_greeting_turn_handoff_bargein_end(
    call: tuple[Env, dict[str, SpyChat], FakeLangfuse],
) -> None:
    env, chats, langfuse = call
    async with connect(env.app, PATH) as conn:
        await conn.send_json(env.auth())
        ready = await conn.receive()
        assert isinstance(ready, dict) and ready["type"] == "ready"
        assert in_order(await seen_until(conn, "turn.done"), ["audio.start", "audio", "turn.done"])

        await speak(conn)
        first = await seen_until(conn, "turn.done")
        assert in_order(first, ["speech.start", "transcript.partial", "speech.end", "transcript.final"])
        assert in_order(first, ["transcript.final", "handoff", "agent.text.delta", "audio", "turn.done"])

        chats["billing"].hang = True  # the next answer is still streaming when the caller talks over it
        await speak(conn)  # frames land during the previous answer's playback
        assert in_order(await seen_until(conn, "transcript.final"), ["audio.stop", "transcript.final"])
        await until(conn, "audio.start")
        for _ in range(3):  # a sentence only counts as heard once the next audio is pulled
            while not isinstance(await conn.receive(), bytes):
                pass
        await speak(conn, then_silence=False)
        stop = await until(conn, "audio.stop")
        assert stop["reason"] == "barge_in"
        await conn.send_json({"type": "end"})
        assert await conn.closed() == 1000

    env.app.state.langfuse = None  # the HTTP middleware wants a real client; the call is over
    conv_id = UUID(ready["conversation_id"])
    async with AsyncClient(transport=ASGITransport(app=env.app), base_url="http://t") as client:
        body = (await client.get(f"/api/v1/conversations/{conv_id}", headers={"Authorization": f"Bearer {env.token()}"})).json()
    summary = body["summary"]
    assert (summary["ended_reason"], summary["handoff_count"]) == ("client_end", 1)
    assert summary["interrupted_turns"] == 1
    assert [t["kind"] for t in body["turns"]] == ["greeting", "caller", "caller"]
    assert [t["interrupted"] for t in body["turns"]] == [False, False, True]
    assert any(m["role"] == "assistant" and m["interrupted"] for m in body["messages"])
    assert len(body["handoffs"]) == 1
    stages = {u["stage"]: u for t in body["turns"] for u in t["usage"]}
    assert {"stt", "llm", "tts"} <= stages.keys()
    assert all(stages[s]["cost_inr"] is not None for s in ("stt", "llm", "tts"))
    assert summary["price_known"] is True and summary["cost_inr"] is not None

    async with env.factory() as s:
        samples = (await s.execute(select(LatencySample).where(col(LatencySample.conversation_id) == conv_id))).scalars().all()
    assert {x.stage for x in samples} >= {Stage.greet, Stage.stt, Stage.llm, Stage.tts, Stage.e2e}
    assert {x.source for x in samples} == {SampleSource.live}
    assert [x.first_turn for x in samples if x.stage == Stage.e2e] == [True]  # the cut-off turn has no gap
    assert (Stage.eos in {x.stage for x in samples}) is EOS_RECORDED
    columns = [c for t in SQLModel.metadata.tables.values() for c in t.columns]
    assert not [c for c in columns if c.name == "audio_ref" or isinstance(c.type, LargeBinary)]
    assert CALLER_NAME not in json.dumps(langfuse.log, default=str)


async def test_unpriced_call_reports_cost_none(session_factory: async_sessionmaker[AsyncSession]) -> None:
    async with session_factory() as s:  # no seed_prices: nothing can be priced
        app = App(name="Acme", slug="acme")
        user = User(email="a@example.com", hashed_password=hash_password("pw-long-enough"))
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
    web.state.providers = (stt, tts, lambda _a: SpyChat(script=[[content("Hello there."), usage(5, 3)]]))
    env = Env(web, session_factory, user, app.id)
    async with connect(web, PATH) as conn:
        await conn.send_json(env.auth())
        ready = await conn.receive()
        assert isinstance(ready, dict)
        await until(conn, "turn.done")
        await conn.send_json({"type": "end"})
        await conn.closed()
    async with AsyncClient(transport=ASGITransport(app=web), base_url="http://t") as client:
        url = f"/api/v1/conversations/{ready['conversation_id']}"
        summary = (await client.get(url, headers={"Authorization": f"Bearer {env.token()}"})).json()["summary"]
    assert summary["cost_inr"] is None and summary["price_known"] is False
