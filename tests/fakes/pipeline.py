"""Shared setup for the turn pipeline tests: seeded app, scripted chats, stub TTS, recording Langfuse."""

import asyncio
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from langchain_core.callbacks import AsyncCallbackManagerForLLMRun
from langchain_core.messages import BaseMessage
from langchain_core.outputs import ChatGenerationChunk
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from tests.fakes.chat import ScriptedChat

from vap.core.config import get_settings
from vap.models import Agent, App, Conversation, User
from vap.models.enums import Channel, TurnKind
from vap.runtime.events import ServerEvent
from vap.runtime.pipeline import CallState, TurnDeps, TurnInput, run_turn
from vap.runtime.tracing import CallTracer
from vap.seed.prices import seed_prices
from vap.services.runtime_prompt import CallerContext
from vap.voice.protocols import TtsConfig, TtsSession
from vap.voice.stubs import StubTts

CALLER_NAME = "Asha"
TRANSFER_ARGS = (
    '{"target":"billing","issue_summary":"refund for order 77","announcement":"One moment, connecting you."}'
)


class SpyChat(ScriptedChat):
    """ScriptedChat that records the tool names bound and the messages of every model call."""

    bound: list[list[str]] = Field(default_factory=list)
    seen: list[list[BaseMessage]] = Field(default_factory=list)
    fail: bool = False
    hang: bool = False  # stall after the last chunk, like a model that is still streaming

    def bind_tools(self, tools: Any, **kwargs: Any) -> "SpyChat":  # noqa: ARG002
        self.bound.append([getattr(t, "name", str(t)) for t in tools])
        return self

    async def _astream(
        self, messages: list[BaseMessage], stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None, **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:  # fmt: skip
        self.seen.append(messages)
        if self.fail:
            raise RuntimeError("provider down")
        async for chunk in super()._astream(messages, stop, run_manager, **kwargs):
            yield chunk
        if self.hang:
            await asyncio.sleep(30)


class FakeObservation:
    def __init__(self, log: list[dict[str, Any]], kwargs: dict[str, Any]) -> None:
        self.log, self.trace_id = log, "trace-1"
        log.append(kwargs)

    def start_observation(self, **kwargs: Any) -> "FakeObservation":
        return FakeObservation(self.log, kwargs)

    def update(self, **kwargs: Any) -> "FakeObservation":
        self.log.append(kwargs)
        return self

    def end(self) -> None:
        pass


class FakeLangfuse:
    def __init__(self) -> None:
        self.log: list[dict[str, Any]] = []

    def start_observation(self, **kwargs: Any) -> FakeObservation:
        return FakeObservation(self.log, kwargs)

    def create_event(self, **kwargs: Any) -> None:
        self.log.append(kwargs)


@dataclass
class Rig:
    factory: async_sessionmaker[AsyncSession]
    app: App
    orch: Agent
    billing: Agent
    conv: Conversation
    user: User
    chats: dict[str, SpyChat]
    tts_made: list[StubTts] = field(default_factory=list)
    langfuse: FakeLangfuse = field(default_factory=FakeLangfuse)
    clock: Any = time.monotonic

    def state(self) -> CallState:
        caller = CallerContext(self.user.id, CALLER_NAME, "en-IN")
        return CallState(
            self.conv.id, self.user.id, self.app, self.conv.active_agent_id, caller, 0, self.clock()
        )

    def deps(self) -> TurnDeps:
        async def tts_factory(cfg: TtsConfig) -> TtsSession:
            tts = StubTts(cfg)
            tts.closed = False  # type: ignore[attr-defined]
            real_close = tts.close

            async def close() -> None:
                tts.closed = True  # type: ignore[attr-defined]
                await real_close()

            tts.close = close  # type: ignore[method-assign]
            self.tts_made.append(tts)
            return tts

        tracer = CallTracer(self.langfuse, self.conv.id, self.state().caller)  # type: ignore[arg-type]
        return TurnDeps(
            self.factory, get_settings(), lambda a: self.chats[a.slug], tts_factory, tracer, self.clock
        )

    def deps_run(self, state: CallState, inp: TurnInput) -> AsyncIterator[ServerEvent | bytes]:
        return run_turn(self.deps(), state, inp)

    async def run(self, state: CallState, inp: TurnInput) -> list[ServerEvent | bytes]:
        return [ev async for ev in run_turn(self.deps(), state, inp)]


def caller_input(text: str = "hello there", **kw: Any) -> TurnInput:
    return TurnInput(text, TurnKind.caller, 1, kw.pop("speech_end_at", None), kw.pop("eos_ms", None),
                     kw.pop("stt_ms", None), kw.pop("stt_audio_ms", 0))  # fmt: skip


def greeting_input() -> TurnInput:
    return TurnInput(None, TurnKind.greeting, None, None, None, None, 0)


async def make_rig(
    factory: async_sessionmaker[AsyncSession], orch_script: list[list[Any]], billing_script: list[list[Any]]
) -> Rig:
    async with factory() as s:
        await seed_prices(s)
        app = App(name="Acme", slug="acme")
        user = User(email="a@example.com", hashed_password="x")  # noqa: S106
        s.add_all([app, user])
        await s.flush()

        def agent(slug: str, speaker: str, *, orch: bool = False) -> Agent:
            return Agent(
                app_id=app.id, name=slug.title(), slug=slug, description="d", instructions="i",
                is_orchestrator=orch, voice={"model": "bulbul:v4-flash", "speaker": speaker},
            )  # fmt: skip

        orch, billing = agent("front", "voiceA", orch=True), agent("billing", "voiceB")
        s.add_all([orch, billing])
        await s.flush()
        conv = Conversation(
            user_id=user.id, app_id=app.id, entry_agent_id=orch.id, active_agent_id=orch.id,
            caller_ref=str(user.id), channel=Channel.voice,
        )  # fmt: skip
        s.add(conv)
        await s.commit()
        for obj in (app, user, orch, billing, conv):
            await s.refresh(obj)
    chats = {"front": SpyChat(script=orch_script), "billing": SpyChat(script=billing_script)}
    return Rig(factory, app, orch, billing, conv, user, chats)


def conversation_id_str(rig: Rig) -> str:
    return str(UUID(str(rig.conv.id)))
