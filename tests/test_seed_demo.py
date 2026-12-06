import asyncio
from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from vap.cli import _seed_demo
from vap.models.enums import TemplateKind
from vap.schemas.agent import AgentCreate
from vap.seed.demo import AGENTS, APP, BENGALI_AGENT, TEMPLATES, seed_bengali_agent, seed_demo
from vap.services import agent_service, app_service, template_service

APPS_URL = "/api/v1/admin/apps"


async def _demo_app_id(session: AsyncSession) -> UUID:
    apps = await app_service.list_apps(session, include_inactive=True)
    return next(a.id for a in apps if a.slug == APP.slug)


async def test_seed_creates_ready_app_with_one_orchestrator(
    session: AsyncSession, client: AsyncClient, admin_headers: dict[str, str]
) -> None:
    counts = await seed_demo(session)

    assert counts == {"templates": 3, "apps": 1, "agents": 4}
    body = (await client.get(APPS_URL, headers=admin_headers)).json()
    demo = next(a for a in body if a["slug"] == "demo-bank")
    assert demo["ready"] is True
    assert demo["agent_count"] == 4
    agents = await agent_service.list_agents(session, UUID(demo["id"]), include_inactive=False)
    orchestrators = [a for a in agents if a.is_orchestrator]
    assert [a.slug for a in orchestrators] == ["front-desk"]


async def test_second_run_creates_nothing(session: AsyncSession) -> None:
    await seed_demo(session)
    assert await seed_demo(session) == {"templates": 0, "apps": 0, "agents": 0}


async def test_cli_wrapper_is_idempotent(session_factory: async_sessionmaker[AsyncSession]) -> None:
    assert (await _seed_demo(session_factory))["agents"] == 5
    assert (await _seed_demo(session_factory))["agents"] == 0


async def test_edited_instructions_are_not_overwritten(session: AsyncSession) -> None:
    await seed_demo(session)
    app_id = await _demo_app_id(session)
    agents = await agent_service.list_agents(session, app_id, include_inactive=True)
    billing = next(a for a in agents if a.slug == "billing")
    billing_id = billing.id
    billing.instructions = "edited by admin"
    session.add(billing)
    await session.commit()

    await seed_demo(session)

    session.expire_all()
    assert (await agent_service.get_agent(session, billing_id)).instructions == "edited by admin"


async def test_seeded_agents_validate_through_agent_create() -> None:
    assert [a.slug for a in AGENTS][0] == "front-desk"
    for spec in AGENTS:
        AgentCreate.model_validate(spec.model_dump())
    assert len({a.voice.speaker for a in AGENTS}) == len(AGENTS)


async def test_templates_have_expected_kinds(session: AsyncSession) -> None:
    await seed_demo(session)
    kinds = {t.name: t.kind for t in await template_service.list_templates(session)}
    assert kinds == {
        "Warm and concise": TemplateKind.tone,
        "Formal and precise": TemplateKind.tone,
        "Verify before acting": TemplateKind.instructions,
    }
    assert {t.name for t in TEMPLATES} == set(kinds)


async def test_deactivated_demo_app_is_not_reseeded(session: AsyncSession) -> None:
    await seed_demo(session)
    await app_service.deactivate_app(session, await _demo_app_id(session))

    assert await seed_demo(session) == {"templates": 0, "apps": 0, "agents": 0}


async def test_failure_midway_leaves_nothing_and_retry_succeeds(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = agent_service.create_agent
    calls = 0

    async def flaky(*args: Any, **kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        if calls == 3:
            raise RuntimeError("boom")
        return await real(*args, **kwargs)

    monkeypatch.setattr(agent_service, "create_agent", flaky)
    with pytest.raises(RuntimeError):
        await seed_demo(session)
    assert await app_service.list_apps(session, include_inactive=True) == []
    assert await template_service.list_templates(session) == []

    monkeypatch.setattr(agent_service, "create_agent", real)
    assert await seed_demo(session) == {"templates": 3, "apps": 1, "agents": 4}


async def test_concurrent_runs_seed_exactly_once(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run() -> dict[str, int]:
        async with session_factory() as s:
            return await seed_demo(s)

    results = await asyncio.gather(run(), run())

    assert sorted(r["apps"] for r in results) == [0, 1]
    async with session_factory() as s:
        apps = await app_service.list_apps(s, include_inactive=True)
        assert [a.slug for a in apps] == ["demo-bank"]
        assert apps[0].agent_count == 4
        assert len(await template_service.list_templates(s)) == 3


async def test_bengali_agent_is_added_to_existing_app(session: AsyncSession) -> None:
    await seed_demo(session)

    assert await seed_bengali_agent(session) == 1
    assert await seed_bengali_agent(session) == 0
    agents = await agent_service.list_agents(session, await _demo_app_id(session), include_inactive=True)
    assert sorted(a.slug for a in agents if a.slug == BENGALI_AGENT.slug) == ["bangla-support"]
    assert len(agents) == len(AGENTS) + 1


async def test_deactivated_bengali_agent_is_not_recreated(session: AsyncSession) -> None:
    await seed_demo(session)
    await seed_bengali_agent(session)
    app_id = await _demo_app_id(session)
    agents = await agent_service.list_agents(session, app_id, include_inactive=True)
    bengali = next(a for a in agents if a.slug == "bangla-support")
    await agent_service.deactivate_agent(session, bengali.id)

    assert await seed_bengali_agent(session) == 0
    agents = await agent_service.list_agents(session, app_id, include_inactive=True)
    assert [a.slug for a in agents if a.slug == "bangla-support"] == ["bangla-support"]


async def test_bengali_agent_skipped_when_demo_app_missing(session: AsyncSession) -> None:
    assert await seed_bengali_agent(session) == 0
    assert await app_service.list_apps(session, include_inactive=True) == []


async def test_bengali_agent_validates_through_agent_create() -> None:
    validated = AgentCreate.model_validate(BENGALI_AGENT.model_dump())
    assert validated.languages == ["bn-IN", "en-IN"]
    assert validated.voice.model == "bulbul:v4-flash"
    assert validated.is_orchestrator is False
