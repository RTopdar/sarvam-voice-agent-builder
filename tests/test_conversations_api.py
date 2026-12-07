from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from tests.conftest import USER_EMAIL

from vap.models import Agent, AgentRun, App, Conversation, HandoffEvent, Message, UsageEvent, User
from vap.models.enums import Channel, MessageRole, Stage, TurnKind

USER_URL = "/api/v1/conversations"
ADMIN_URL = "/api/v1/admin/conversations"


async def _member(session: AsyncSession) -> User:
    return (await session.execute(select(User).where(User.email == USER_EMAIL))).scalar_one()


async def _app(session: AsyncSession, slug: str) -> tuple[App, Agent]:
    app = App(name=f"App {slug}", slug=slug)
    session.add(app)
    await session.flush()
    agent = Agent(app_id=app.id, name=f"Agent {slug}", slug="a", description="d", instructions="i")
    session.add(agent)
    await session.flush()
    return app, agent


async def _conv(session: AsyncSession, user: User, app: App, agent: Agent) -> Conversation:
    conv = Conversation(
        user_id=user.id, app_id=app.id, entry_agent_id=agent.id, active_agent_id=agent.id,
        caller_ref="c", channel=Channel.voice,
    )  # fmt: skip
    session.add(conv)
    await session.flush()
    return conv


async def _other_user(session: AsyncSession) -> User:
    other = User(email="other@example.com", hashed_password="x")  # noqa: S106
    session.add(other)
    await session.flush()
    return other


async def test_user_lists_only_own_conversations(
    client: AsyncClient, user_headers: dict[str, str], session: AsyncSession
) -> None:
    app, agent = await _app(session, "one")
    mine = await _conv(session, await _member(session), app, agent)
    await _conv(session, await _other_user(session), app, agent)
    await session.commit()
    body = (await client.get(USER_URL, headers=user_headers)).json()
    assert [row["id"] for row in body] == [str(mine.id)]
    assert body[0]["app_name"] == "App one"


async def test_user_gets_404_for_others_conversation(
    client: AsyncClient, user_headers: dict[str, str], session: AsyncSession
) -> None:
    app, agent = await _app(session, "one")
    theirs = await _conv(session, await _other_user(session), app, agent)
    await session.commit()
    assert (await client.get(f"{USER_URL}/{theirs.id}", headers=user_headers)).status_code == 404


async def test_admin_lists_across_users_and_filters_by_app(
    client: AsyncClient, admin_headers: dict[str, str], session: AsyncSession
) -> None:
    one, agent_one = await _app(session, "one")
    two, agent_two = await _app(session, "two")
    member = await _other_user(session)
    await _conv(session, member, one, agent_one)
    second = await _conv(session, member, two, agent_two)
    await session.commit()
    assert len((await client.get(ADMIN_URL, headers=admin_headers)).json()) == 2
    by_app = (await client.get(ADMIN_URL, params={"app_id": str(two.id)}, headers=admin_headers)).json()
    assert [row["id"] for row in by_app] == [str(second.id)]
    by_user = (await client.get(ADMIN_URL, params={"user_id": str(member.id)}, headers=admin_headers)).json()
    assert len(by_user) == 2
    assert (await client.get(f"{ADMIN_URL}/{second.id}", headers=admin_headers)).status_code == 200


async def _seed_detail(
    session: AsyncSession, member: User, *, priced: bool
) -> tuple[Conversation, Agent]:
    app, agent = await _app(session, "one")
    target = Agent(app_id=app.id, name="Billing", slug="b", description="d", instructions="i")
    session.add(target)
    conv = await _conv(session, member, app, agent)
    await session.flush()
    run = AgentRun(
        conversation_id=conv.id, agent_id=agent.id, index=0, kind=TurnKind.caller, eos_ms=120, gap_ms=900
    )
    session.add(run)
    await session.flush()
    session.add_all(
        [
            Message(conversation_id=conv.id, run_id=run.id, agent_id=agent.id, role=MessageRole.assistant,
                    content="hello", output_tokens=5),
            HandoffEvent(conversation_id=conv.id, run_id=run.id, from_agent_id=agent.id,
                         to_agent_id=target.id, issue_summary="bill", announcement="one moment", confirmed=True),
            UsageEvent(conversation_id=conv.id, run_id=run.id, stage=Stage.llm, model_id="m",
                       output_tokens=5, cost_inr=Decimal("0.5")),
            UsageEvent(conversation_id=conv.id, run_id=run.id, stage=Stage.tts, model_id="t", chars=9,
                       cost_inr=Decimal("0.25") if priced else None),
        ]
    )  # fmt: skip
    conv.handoff_count = 1
    await session.commit()
    return conv, agent


async def test_detail_includes_turn_latency_usage_and_handoffs(
    client: AsyncClient, user_headers: dict[str, str], session: AsyncSession
) -> None:
    conv, _ = await _seed_detail(session, await _member(session), priced=True)
    body = (await client.get(f"{USER_URL}/{conv.id}", headers=user_headers)).json()
    turn = body["turns"][0]
    assert turn["latency"]["eos_ms"] == 120
    assert turn["latency"]["gap_ms"] == 900
    assert {u["stage"] for u in turn["usage"]} == {"llm", "tts"}
    assert Decimal(turn["cost_inr"]) == Decimal("0.75")
    assert body["handoffs"][0]["from_agent"] == "Agent one"
    assert body["handoffs"][0]["to_agent"] == "Billing"
    assert body["messages"][0]["text"] == "hello"
    assert body["messages"][0]["agent_name"] == "Agent one"
    assert body["summary"]["turns"] == 1
    assert body["summary"]["interrupted_turns"] == 0
    assert body["summary"]["handoff_count"] == 1
    assert Decimal(body["summary"]["cost_inr"]) == Decimal("0.75")
    assert body["summary"]["price_known"] is True


async def test_detail_cost_none_when_any_stage_unpriced(
    client: AsyncClient, admin_headers: dict[str, str], session: AsyncSession
) -> None:
    conv, _ = await _seed_detail(session, await _other_user(session), priced=False)
    body = (await client.get(f"{ADMIN_URL}/{conv.id}", headers=admin_headers)).json()
    assert body["summary"]["cost_inr"] is None
    assert body["summary"]["price_known"] is False
    assert body["turns"][0]["cost_inr"] is None
    listed = (await client.get(ADMIN_URL, headers=admin_headers)).json()
    assert listed[0]["cost_inr"] is None


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 201}, {"offset": -1}])
async def test_limit_bounds_422(client: AsyncClient, user_headers: dict[str, str], params: dict) -> None:
    assert (await client.get(USER_URL, params=params, headers=user_headers)).status_code == 422


async def test_requires_login(client: AsyncClient) -> None:
    assert (await client.get(USER_URL)).status_code == 401




async def test_list_and_detail_count_interrupted_turns(
    client: AsyncClient, user_headers: dict[str, str], session: AsyncSession
) -> None:
    app, agent = await _app(session, "int")
    conv = await _conv(session, await _member(session), app, agent)
    for i, hit in enumerate((True, False, True)):
        session.add(AgentRun(conversation_id=conv.id, agent_id=agent.id, index=i, kind=TurnKind.caller,
                             interrupted=hit))  # fmt: skip
    await session.commit()
    (row,) = (await client.get(USER_URL, headers=user_headers)).json()
    assert row["interrupted_turns"] == 2 and row["turns"] == 3
    body = (await client.get(f"{USER_URL}/{conv.id}", headers=user_headers)).json()
    assert body["summary"]["interrupted_turns"] == 2
