import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from vap.models import (
    Agent,
    AgentRun,
    App,
    Conversation,
    HandoffEvent,
    Message,
    ToolCall,
    UsageEvent,
    User,
)
from vap.models.enums import Channel, MessageRole, Stage, TurnKind
from vap.repositories import conversations as repo


async def _world(session: AsyncSession) -> tuple[App, Agent, User, User]:
    app = App(name="One", slug="one")
    user_a = User(email="a@example.com", hashed_password="x")  # noqa: S106
    user_b = User(email="b@example.com", hashed_password="x")  # noqa: S106
    session.add_all([app, user_a, user_b])
    await session.flush()
    agent = Agent(app_id=app.id, name="A", slug="a", description="d", instructions="i")
    session.add(agent)
    await session.flush()
    return app, agent, user_a, user_b


def _conv(app: App, agent: Agent, user: User) -> Conversation:
    return Conversation(
        user_id=user.id,
        app_id=app.id,
        entry_agent_id=agent.id,
        active_agent_id=agent.id,
        caller_ref=str(user.id),
        channel=Channel.voice,
    )


async def test_conversation_for_other_user_is_none(session: AsyncSession) -> None:
    app, agent, user_a, user_b = await _world(session)
    conv = _conv(app, agent, user_a)
    session.add(conv)
    await session.commit()
    assert await repo.get_for_user(session, conv.id, user_b.id) is None
    assert (await repo.get_for_user(session, conv.id, user_a.id)) is not None
    assert (await repo.get_any(session, conv.id)) is not None


async def test_list_conversations_user_filter(session: AsyncSession) -> None:
    app, agent, user_a, user_b = await _world(session)
    mine, theirs = _conv(app, agent, user_a), _conv(app, agent, user_b)
    session.add_all([mine, theirs])
    await session.commit()
    only_a = await repo.list_conversations(session, user_id=user_a.id, app_id=None, limit=10, offset=0)
    assert [c.id for c in only_a] == [mine.id]
    everyone = await repo.list_conversations(session, user_id=None, app_id=app.id, limit=10, offset=0)
    assert {c.id for c in everyone} == {mine.id, theirs.id}


async def _turn(session: AsyncSession, conv: Conversation, agent: Agent, index: int) -> AgentRun:
    run = AgentRun(conversation_id=conv.id, agent_id=agent.id, index=index, kind=TurnKind.caller)
    session.add(run)
    await session.flush()
    return run


async def test_recent_messages_window_oldest_first(session: AsyncSession) -> None:
    app, agent, user_a, _ = await _world(session)
    conv = _conv(app, agent, user_a)
    session.add(conv)
    await session.flush()
    run = await _turn(session, conv, agent, 0)
    for n in range(5):
        session.add(
            Message(conversation_id=conv.id, run_id=run.id, role=MessageRole.user, content=f"m{n}")
        )
        await session.flush()
    await session.commit()
    window = await repo.recent_messages(session, conv.id, 3)
    assert [m.content for m in window] == ["m2", "m3", "m4"]
    assert await repo.next_turn_index(session, conv.id) == 1


async def test_next_turn_index_starts_at_zero(session: AsyncSession) -> None:
    app, agent, user_a, _ = await _world(session)
    conv = _conv(app, agent, user_a)
    session.add(conv)
    await session.commit()
    assert await repo.next_turn_index(session, conv.id) == 0


async def test_tool_call_key_unique_per_conversation(session: AsyncSession) -> None:
    app, agent, user_a, _ = await _world(session)
    conv = _conv(app, agent, user_a)
    session.add(conv)
    await session.flush()
    run = await _turn(session, conv, agent, 0)

    def call() -> ToolCall:
        return ToolCall(
            conversation_id=conv.id,
            run_id=run.id,
            agent_id=agent.id,
            tool="lookup",
            args_hash="h",
            idempotency_key="k1",
            status="ok",
            duration_ms=5,
            cached_hit=False,
        )

    session.add(call())
    await session.commit()
    session.add(call())
    with pytest.raises(IntegrityError):
        await session.commit()


async def test_turn_bundle_collects_everything(session: AsyncSession) -> None:
    app, agent, user_a, _ = await _world(session)
    conv = _conv(app, agent, user_a)
    session.add(conv)
    await session.flush()
    run = await _turn(session, conv, agent, 0)
    session.add_all(
        [
            Message(conversation_id=conv.id, run_id=run.id, role=MessageRole.assistant, content="hi"),
            HandoffEvent(
                conversation_id=conv.id,
                run_id=run.id,
                from_agent_id=agent.id,
                to_agent_id=agent.id,
                issue_summary="s",
                announcement="a",
            ),
            UsageEvent(
                conversation_id=conv.id,
                run_id=run.id,
                stage=Stage.llm,
                model_id="m",
                estimated=False,
            ),
        ]
    )
    await session.commit()
    bundle = await repo.turn_bundle(session, conv.id)
    assert (len(bundle.messages), len(bundle.turns), len(bundle.usage), len(bundle.handoffs)) == (
        1,
        1,
        1,
        1,
    )
    assert bundle.tool_calls == []


def test_greet_stage_and_turn_columns_exist() -> None:
    assert Stage.greet == "greet"
    assert AgentRun.greet_ms is not None
