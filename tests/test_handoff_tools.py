from typing import Any
from uuid import UUID

import pytest
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolCallLimitMiddleware
from langchain_core.tools import BaseTool, StructuredTool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlmodel import col, select

from vap.core.config import Settings, get_settings
from vap.models import Agent, AgentRun, App, Conversation, ToolCall, User
from vap.models.enums import Channel, TurnKind
from vap.repositories import agents as agents_repo
from vap.runtime.handoff import allowed_targets, make_transfer_tool, tools_for_turn
from vap.runtime.tools import ToolCtx, guard_tool, limit_middleware

Factory = async_sessionmaker[AsyncSession]


def _agent(app: App, slug: str, *, orchestrator: bool = False, active: bool = True) -> Agent:
    return Agent(
        app_id=app.id, name=slug, slug=slug, description="d", instructions="i",
        is_orchestrator=orchestrator, is_active=active,
    )  # fmt: skip


async def _roster(session: AsyncSession, app: App) -> list[Agent]:
    return await agents_repo.list_agents(session, app.id, include_inactive=False)


async def test_orchestrator_targets_are_active_departments(session: AsyncSession) -> None:
    app = App(name="A", slug="a")
    session.add(app)
    await session.flush()
    orch = _agent(app, "orch", orchestrator=True)
    session.add_all([orch, _agent(app, "billing"), _agent(app, "old", active=False)])
    await session.commit()
    targets = allowed_targets(orch, await _roster(session, app))
    assert set(targets) == {"billing"}
    # a department added later is a valid target the next time the roster is read
    session.add(_agent(app, "bangla-support"))
    await session.commit()
    assert set(allowed_targets(orch, await _roster(session, app))) == {"billing", "bangla-support"}


async def test_department_can_only_target_orchestrator(session: AsyncSession) -> None:
    app = App(name="A", slug="a")
    session.add(app)
    await session.flush()
    orch, billing, support = _agent(app, "orch", orchestrator=True), _agent(app, "billing"), _agent(app, "support")
    session.add_all([orch, billing, support])
    await session.commit()
    targets = allowed_targets(billing, await _roster(session, app))
    assert targets == {"orchestrator": orch}


def test_no_transfer_tool_when_disabled() -> None:
    app_id = UUID(int=1)
    orch = Agent(app_id=app_id, name="o", slug="o", description="d", instructions="i", is_orchestrator=True)
    dept = Agent(app_id=app_id, name="b", slug="billing", description="d", instructions="i")
    names = lambda ts: [t.name for t in ts]  # noqa: E731
    assert names(tools_for_turn(orch, [orch, dept], handoff_allowed=True, extra=[])) == ["transfer_to"]
    assert names(tools_for_turn(orch, [orch, dept], handoff_allowed=False, extra=[])) == []


def test_transfer_tool_is_return_direct_with_literal_targets() -> None:
    tool = make_transfer_tool(["billing", "support"])
    assert tool.name == "transfer_to"
    assert tool.return_direct is True
    schema = tool.get_input_schema().model_json_schema()
    assert schema["properties"]["target"]["enum"] == ["billing", "support"]
    assert set(schema["required"]) == {"target", "issue_summary", "announcement"}
    assert tool.invoke({"target": "billing", "issue_summary": "s", "announcement": "a"}) == "transferring"


def test_invalid_target_does_not_crash() -> None:
    tool = make_transfer_tool(["billing"])
    # D-LLM-4: the factory turns schema errors into an error ToolMessage; here the schema must reject it
    with pytest.raises(Exception, match="billing"):
        tool.invoke({"target": "nope", "issue_summary": "s", "announcement": "a"})
    with pytest.raises(Exception, match="issue_summary"):
        tool.invoke({"target": "billing", "issue_summary": "", "announcement": "a"})


class Counting:
    def __init__(self) -> None:
        self.calls = 0

    def tool(self) -> StructuredTool:
        def lookup(q: str, request_id: str = "") -> str:
            self.calls += 1
            return f"result-{q}-{self.calls}"

        return StructuredTool.from_function(lookup, name="lookup", description="d")


class World:
    def __init__(self, factory: Factory, conv: Conversation, agent: Agent, runs: list[AgentRun]) -> None:
        self.factory, self.conv, self.agent, self.runs = factory, conv, agent, runs

    def ctx(self, run: int = 0, used: int = 0, cap: int = 20) -> ToolCtx:
        return ToolCtx(self.conv.id, self.runs[run].id, self.agent.id, self.factory, used, cap)

    async def rows(self) -> list[ToolCall]:
        async with self.factory() as s:
            return list((await s.execute(select(ToolCall).order_by(col(ToolCall.created_at)))).scalars())


@pytest.fixture
async def world(session_factory: Factory) -> World:
    async with session_factory() as s:
        app, user = App(name="A", slug="a"), User(email="u@example.com", hashed_password="x")  # noqa: S106
        s.add_all([app, user])
        await s.flush()
        agent = _agent(app, "orch", orchestrator=True)
        s.add(agent)
        await s.flush()
        conv = Conversation(
            user_id=user.id, app_id=app.id, entry_agent_id=agent.id, active_agent_id=agent.id,
            caller_ref="c", channel=Channel.voice,
        )  # fmt: skip
        s.add(conv)
        await s.flush()
        runs = [AgentRun(conversation_id=conv.id, agent_id=agent.id, index=i, kind=TurnKind.caller) for i in range(2)]
        s.add_all(runs)
        await s.commit()
        return World(session_factory, conv, agent, runs)


async def _call(tool: BaseTool, **args: Any) -> str:
    return str(await tool.ainvoke(args))


async def test_identical_read_only_call_in_turn_executes_once(world: World) -> None:
    fake = Counting()
    tool = guard_tool(fake.tool(), world.ctx(), side_effecting=False)
    first, second = await _call(tool, q="x"), await _call(tool, q="x")
    assert fake.calls == 1
    assert first == second
    rows = await world.rows()
    assert [r.cached_hit for r in rows] == [False, True]
    assert len(await world.rows()) == 2


async def test_read_only_call_reexecutes_next_turn(world: World) -> None:
    fake = Counting()
    await _call(guard_tool(fake.tool(), world.ctx(0), side_effecting=False), q="x")
    await _call(guard_tool(fake.tool(), world.ctx(1), side_effecting=False), q="x")
    assert fake.calls == 2


async def test_side_effecting_call_not_repeated_next_turn(world: World) -> None:
    fake = Counting()
    await _call(guard_tool(fake.tool(), world.ctx(0), side_effecting=True), q="x")
    again = await _call(guard_tool(fake.tool(), world.ctx(1), side_effecting=True), q="x")
    assert fake.calls == 1
    assert again == "result-x-1"


async def test_new_request_id_allows_repeat(world: World) -> None:
    fake = Counting()
    tool = guard_tool(fake.tool(), world.ctx(), side_effecting=True)
    await _call(tool, q="x", request_id="r1")
    await _call(tool, q="x", request_id="r2")
    assert fake.calls == 2


async def test_loop_guard_refuses_third_identical_call(world: World) -> None:
    fake = Counting()
    tool = guard_tool(fake.tool(), world.ctx(), side_effecting=False)
    outs = [await _call(tool, q="x") for _ in range(3)]
    assert fake.calls == 1
    assert "repeat" in outs[2].lower()
    assert [r.status for r in await world.rows()] == ["ok", "ok", "refused"]


async def test_conversation_tool_cap_returns_message_not_exception(world: World) -> None:
    fake = Counting()
    tool = guard_tool(fake.tool(), world.ctx(used=20), side_effecting=False)
    assert await _call(tool, q="x") == "Tool limit reached; answer without tools."
    assert fake.calls == 0
    assert [r.status for r in await world.rows()] == ["capped"]


async def test_tool_exception_is_recorded_not_raised(world: World) -> None:
    def boom(q: str) -> str:
        raise RuntimeError("secret detail")

    tool = guard_tool(StructuredTool.from_function(boom, name="boom", description="d"), world.ctx(), side_effecting=False)
    out = await _call(tool, q="x")
    assert "secret detail" not in out
    assert [r.status for r in await world.rows()] == ["error"]


def test_limit_middleware_uses_settings() -> None:
    settings = get_settings().model_copy(update={"max_tool_calls_per_turn": 3, "max_model_calls_per_turn": 2})
    tool_mw, model_mw = limit_middleware(settings)
    assert isinstance(tool_mw, ToolCallLimitMiddleware) and isinstance(model_mw, ModelCallLimitMiddleware)
    assert (tool_mw.run_limit, tool_mw.exit_behavior) == (3, "continue")
    assert model_mw.run_limit == 2
    # the per-conversation budget left is the tighter bound
    tight, _ = limit_middleware(settings, conversation_calls_used=settings.max_tool_calls_per_conversation - 1)
    assert tight.run_limit == 1  # type: ignore[attr-defined]


def test_settings_defaults() -> None:
    s = Settings(database_url="sqlite+aiosqlite:///:memory:", jwt_secret="x" * 40)  # type: ignore[arg-type]
    assert (s.max_tool_calls_per_turn, s.max_tool_calls_per_conversation) == (5, 20)
    assert (s.max_model_calls_per_turn, s.max_handoffs_per_conversation, s.tool_loop_repeat_limit) == (4, 6, 2)
