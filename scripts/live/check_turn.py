"""One text-seam turn, real LLM and TTS, scratch Postgres database. VAP_LIVE=1, cap 2 LLM calls, 400 chars."""

# ruff: noqa: S101

import asyncio
import sys
import time
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel import SQLModel, select

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # run as a plain script
from scripts.live._guard import SpendGuard, require_live  # noqa: E402

import vap.models  # noqa: E402, F401
from vap.core.config import get_settings  # noqa: E402
from vap.db.engine import make_session_factory  # noqa: E402
from vap.models import Agent, App, Conversation, UsageEvent, User  # noqa: E402
from vap.models.enums import Channel, Stage, TurnKind  # noqa: E402
from vap.runtime.events import TurnDone  # noqa: E402
from vap.runtime.llm_turn import make_chat_model  # noqa: E402
from vap.runtime.pipeline import CallState, TurnDeps, TurnInput, run_turn  # noqa: E402
from vap.runtime.tracing import CallTracer  # noqa: E402
from vap.seed.prices import seed_prices  # noqa: E402
from vap.services.runtime_prompt import CallerContext  # noqa: E402
from vap.voice.sarvam_tts import sarvam_tts_factory  # noqa: E402

MAX_LLM_CALLS, MAX_TTS_CHARS = 2, 400


async def main() -> None:
    """One caller turn through run_turn with real Sarvam LLM and TTS, on a throwaway database."""
    key = SecretStr(require_live("check_turn"))
    # the caps are charged up front, at their maximum, so the run cannot exceed them
    guard = SpendGuard(Decimal("1"), max_audio_s=0, max_tts_chars=MAX_TTS_CHARS, max_llm_calls=MAX_LLM_CALLS)
    guard.charge_llm(MAX_LLM_CALLS)
    guard.charge_tts(MAX_TTS_CHARS)
    settings = get_settings()
    base = make_url(settings.database_url)
    # a scratch database keeps the live run away from the dev data; it is dropped in `finally`
    scratch = f"vap_scratch_{uuid4().hex[:8]}"
    admin = create_async_engine(base, isolation_level="AUTOCOMMIT")
    async with admin.connect() as conn:
        await conn.execute(text(f'CREATE DATABASE "{scratch}"'))
    engine = create_async_engine(base.set(database=scratch))
    try:
        async with engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)  # scratch database only, dropped below
        factory = make_session_factory(engine)
        async with factory() as s:
            await seed_prices(s)
            app, user = App(name="Demo", slug="demo"), User(email="live@example.com", hashed_password="x")  # noqa: S106
            s.add_all([app, user])
            await s.flush()
            agent = Agent(
                app_id=app.id, name="Front desk", slug="front", description="front", is_orchestrator=True,
                instructions="You are a friendly front desk agent. Answer in one short sentence.",
            )  # fmt: skip
            s.add(agent)
            await s.flush()
            conv = Conversation(
                user_id=user.id, app_id=app.id, entry_agent_id=agent.id, active_agent_id=agent.id,
                caller_ref=str(user.id), channel=Channel.voice,
            )  # fmt: skip
            s.add(conv)
            await s.commit()
            for obj in (app, user, agent, conv):
                await s.refresh(obj)
        caller = CallerContext(user.id, "Riya", "en-IN")
        tracer = CallTracer(None, conv.id, caller)  # no Langfuse; the tracer still redacts the name
        deps = TurnDeps(
            factory, settings, lambda a: make_chat_model(a, key), sarvam_tts_factory(key), tracer,
            time.monotonic,
        )
        state = CallState(conv.id, user.id, app, agent.id, caller, 0, time.monotonic())
        hello = "Hello, what can you help me with?"
        inp = TurnInput(hello, TurnKind.caller, 1, time.monotonic(), None, None, 0)
        audio_bytes, done = 0, None
        async for ev in run_turn(deps, state, inp):
            if isinstance(ev, bytes):
                audio_bytes += len(ev)
            elif isinstance(ev, TurnDone):
                done = ev
        assert audio_bytes > 0, "no audio"
        assert done is not None and done.cost_inr is not None, f"cost missing: {done}"
        async with factory() as s:
            stages = {e.stage for e in (await s.execute(select(UsageEvent))).scalars()}
            assert {Stage.llm, Stage.tts} <= stages, f"usage stages: {stages}"
        print(f"audio_bytes={audio_bytes} cost_inr={done.cost_inr} latency={done.latency}")
        print(f"spent_inr={guard.spent_inr}")
        print("PASS check_turn")
    finally:
        await engine.dispose()
        async with admin.connect() as conn:
            await conn.execute(text(f'DROP DATABASE IF EXISTS "{scratch}" WITH (FORCE)'))
        await admin.dispose()


asyncio.run(main())
