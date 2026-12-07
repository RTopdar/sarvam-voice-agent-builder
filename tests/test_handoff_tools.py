from typing import Any
from uuid import UUID, uuid4

import pytest
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolCallLimitMiddleware
from langchain_core.tools import BaseTool, StructuredTool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlmodel import col, select

from vap.core.config import Settings, get_settings
from vap.models import Agent, AgentRun, App, Conversation, ToolCall, User
from vap.models.enums import Channel, TurnKind
from vap.repositories import agents as agents_repo
from vap.runtime.handoff import (
    HANDOFF_CAP_MESSAGE,
    HANDOFF_OK,
    HANDOFF_REPEAT_MESSAGE,
    allowed_targets,
    handoff_allowed,
    make_transfer_tool,
    tools_for_turn,
)
from vap.runtime.tools import CAP_MESSAGE, ERROR_MESSAGE, PENDING_TTL_S, ToolCtx, guard_tool, limit_middleware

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


async def test_concurrent_identical_side_effecting_calls_run_once(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio

    from vap.runtime import tools as tools_mod

    # the test DB is one shared connection, where one session's rollback wipes another's pending insert;
    # serialising DB access keeps the interleaving real (both lookups precede the claim) but deterministic
    lock = asyncio.Lock()
    real_lookup, real_claim = tools_mod._lookup, tools_mod._claim  # noqa: SLF001

    async def locked_lookup(*a: Any) -> Any:
        async with lock:
            return await real_lookup(*a)

    async def locked_claim(*a: Any) -> Any:
        async with lock:
            return await real_claim(*a)

    monkeypatch.setattr(tools_mod, "_lookup", locked_lookup)
    monkeypatch.setattr(tools_mod, "_claim", locked_claim)

    runs = 0

    async def slow(q: str) -> str:
        nonlocal runs
        runs += 1
        await asyncio.sleep(0.05)
        return "done"

    tool = guard_tool(
        StructuredTool.from_function(coroutine=slow, name="pay", description="d"), world.ctx(), side_effecting=True
    )
    outs = await asyncio.gather(_call(tool, q="x"), _call(tool, q="x"))
    assert runs == 1
    assert "done" in outs


async def test_pre_claimed_key_is_a_cache_hit_not_an_error(world: World) -> None:
    from vap.runtime.tools import IN_PROGRESS_MESSAGE, _canonical, _digest

    fake = Counting()
    key = _digest(str(world.conv.id), "conv", "lookup", _canonical({"q": "x", "request_id": ""}), "")
    async with world.factory() as s:
        s.add(
            ToolCall(
                conversation_id=world.conv.id, run_id=world.runs[0].id, agent_id=world.agent.id, tool="lookup",
                args_hash="h", idempotency_key=key, status="pending", result=None, duration_ms=0,
            )  # fmt: skip
        )
        await s.commit()
    tool = guard_tool(fake.tool(), world.ctx(), side_effecting=True)
    assert await _call(tool, q="x") == IN_PROGRESS_MESSAGE
    assert fake.calls == 0


async def test_ledger_failure_never_reaches_the_loop(world: World) -> None:
    def broken() -> Any:
        raise RuntimeError("db down")

    fake = Counting()
    ctx = ToolCtx(world.conv.id, world.runs[0].id, world.agent.id, broken, 0)  # type: ignore[arg-type]
    assert (await _call(guard_tool(fake.tool(), ctx, side_effecting=False), q="a")).startswith("result-")
    # a side-effecting call cannot claim its key, so it fails closed instead of running unguarded
    assert await _call(guard_tool(fake.tool(), ctx, side_effecting=True), q="b") == ERROR_MESSAGE
    assert fake.calls == 1
    full = ToolCtx(world.conv.id, world.runs[0].id, world.agent.id, broken, 99, 20)  # type: ignore[arg-type]
    assert await _call(guard_tool(fake.tool(), full, side_effecting=False), q="y") == CAP_MESSAGE


def test_targets_are_scoped_to_the_agents_app() -> None:
    app_a, app_b = UUID(int=1), UUID(int=2)

    def mk(app: UUID, slug: str, *, orch: bool = False, active: bool = True) -> Agent:
        return Agent(
            id=uuid4(), app_id=app, name=slug, slug=slug, description="d", instructions="i",
            is_orchestrator=orch, is_active=active,
        )  # fmt: skip

    orch, mine, foreign, off = mk(app_a, "o", orch=True), mk(app_a, "mine"), mk(app_b, "foreign"), mk(app_a, "off", active=False)
    clash = mk(app_a, "orchestrator")
    assert set(allowed_targets(orch, [orch, mine, foreign, off, clash])) == {"mine"}
    dept = allowed_targets(mine, [mine, orch, clash, mk(app_b, "o2", orch=True)])
    assert dept == {"orchestrator": orch}
    assert allowed_targets(mine, [mine, mk(app_a, "o3", orch=True, active=False)]) == {}


def test_handoff_allowed_rejections() -> None:
    assert handoff_allowed(0, 6, "orch", "billing", set()) == (True, "")
    assert handoff_allowed(6, 6, "orch", "billing", set()) == (False, HANDOFF_CAP_MESSAGE)
    assert handoff_allowed(1, 6, "orch", "billing", {("orch", "billing")}) == (False, HANDOFF_REPEAT_MESSAGE)
    assert handoff_allowed(1, 6, "billing", "orch", {("orch", "billing")})[0] is True


def test_transfer_tool_consults_guard_via_ctx(world: World) -> None:
    ctx = ToolCtx(world.conv.id, world.runs[0].id, world.agent.id, world.factory, 0, handoff_count=0, from_slug="orch")
    tool = make_transfer_tool(["billing"], ctx)
    args = {"target": "billing", "issue_summary": "s", "announcement": "a"}
    assert tool.invoke(args) == HANDOFF_OK
    assert tool.invoke(args) == HANDOFF_REPEAT_MESSAGE  # A->B again in the same turn
    capped = ToolCtx(world.conv.id, world.runs[0].id, world.agent.id, world.factory, 0, handoff_count=6, from_slug="orch")
    assert make_transfer_tool(["billing"], capped).invoke(args) == HANDOFF_CAP_MESSAGE


async def test_invalid_target_gives_error_tool_message_in_agent_loop() -> None:
    from langchain.agents import create_agent
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage

    class Fake(GenericFakeChatModel):
        def bind_tools(self, tools: Any, **kwargs: Any) -> "Fake":  # noqa: ARG002
            return self

    call = {"name": "transfer_to", "id": "1", "args": {"target": "nope", "issue_summary": "s", "announcement": "a"}}
    model = Fake(messages=iter([AIMessage(content="", tool_calls=[call]), AIMessage(content="ok")]))
    result = await create_agent(model, [make_transfer_tool(["billing"])]).ainvoke({"messages": [("user", "hi")]})
    tool_msgs = [m for m in result["messages"] if m.type == "tool"]
    assert [m.status for m in tool_msgs] == ["error"]  # type: ignore[attr-defined]


async def test_cancel_during_tool_settles_pending_row_and_retry_runs(world: World) -> None:
    import asyncio

    started, runs = asyncio.Event(), 0

    async def hang(q: str) -> str:
        nonlocal runs
        runs += 1
        started.set()
        if runs == 1:
            await asyncio.sleep(30)
        return "second"

    tool = guard_tool(
        StructuredTool.from_function(coroutine=hang, name="pay", description="d"), world.ctx(), side_effecting=True
    )
    task = asyncio.create_task(_call(tool, q="x"))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert [r.status for r in await world.rows()] == []
    assert await _call(guard_tool(StructuredTool.from_function(coroutine=hang, name="pay", description="d"),
                                  world.ctx(1), side_effecting=True), q="x") == "second"
    assert runs == 2


async def test_stale_pending_row_is_reclaimed(world: World) -> None:
    from datetime import timedelta

    from vap.models.base import utcnow
    from vap.runtime.tools import _canonical, _digest

    fake = Counting()
    key = _digest(str(world.conv.id), "conv", "lookup", _canonical({"q": "x", "request_id": ""}), "")
    async with world.factory() as s:
        s.add(
            ToolCall(
                conversation_id=world.conv.id, run_id=world.runs[0].id, agent_id=world.agent.id, tool="lookup",
                args_hash="h", idempotency_key=key, status="pending", result=None, duration_ms=0,
                created_at=utcnow() - timedelta(seconds=PENDING_TTL_S + 5),
            )  # fmt: skip
        )
        await s.commit()
    assert (await _call(guard_tool(fake.tool(), world.ctx(), side_effecting=True), q="x")).startswith("result-")
    assert fake.calls == 1


async def test_claim_db_error_fails_the_call_without_running_tool(world: World) -> None:
    from sqlalchemy.exc import OperationalError

    fake = Counting()
    real = world.factory
    calls = 0

    def flaky() -> Any:
        nonlocal calls
        calls += 1
        if calls > 1:  # the lookup works, the claim insert does not
            raise OperationalError("insert", {}, RuntimeError("down"))
        return real()

    ctx = ToolCtx(world.conv.id, world.runs[0].id, world.agent.id, flaky, 0)  # type: ignore[arg-type]
    assert await _call(guard_tool(fake.tool(), ctx, side_effecting=True), q="x") == ERROR_MESSAGE
    assert fake.calls == 0
