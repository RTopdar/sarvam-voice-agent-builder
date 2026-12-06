from uuid import UUID

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from vap.models.agent import Agent

BASE = "/api/v1/admin/apps"
PAYLOAD = {"name": "Demo", "slug": "demo-app"}


async def test_create_app_not_ready_until_orchestrator(
    client: AsyncClient, admin_headers: dict, session: AsyncSession
) -> None:
    created = await client.post(BASE, json=PAYLOAD, headers=admin_headers)
    assert created.status_code == 201
    app_id = created.json()["id"]
    assert created.json()["ready"] is False
    assert created.json()["agent_count"] == 0

    agent = Agent(
        app_id=UUID(app_id),
        name="Orchestrator",
        slug="orchestrator",
        description="",
        instructions="Route the caller.",
        is_orchestrator=True,
    )
    session.add(agent)
    await session.commit()

    patched = await client.patch(
        f"{BASE}/{app_id}",
        json={"orchestrator_agent_id": str(agent.id)},
        headers=admin_headers,
    )
    assert patched.json()["ready"] is True
    assert patched.json()["agent_count"] == 1


async def test_duplicate_slug_409(client: AsyncClient, admin_headers: dict) -> None:
    await client.post(BASE, json=PAYLOAD, headers=admin_headers)
    r = await client.post(BASE, json=PAYLOAD, headers=admin_headers)
    assert r.status_code == 409


async def test_bad_slug_422(client: AsyncClient, admin_headers: dict) -> None:
    r = await client.post(BASE, json={**PAYLOAD, "slug": "Bad Slug!"}, headers=admin_headers)
    assert r.status_code == 422


async def test_history_window_bounds_422(client: AsyncClient, admin_headers: dict) -> None:
    low = await client.post(BASE, json={**PAYLOAD, "history_window": 1}, headers=admin_headers)
    high = await client.post(
        BASE, json={**PAYLOAD, "slug": "other-app", "history_window": 101}, headers=admin_headers
    )
    assert low.status_code == 422
    assert high.status_code == 422


async def test_delete_soft_deactivates(client: AsyncClient, admin_headers: dict) -> None:
    app_id = (await client.post(BASE, json=PAYLOAD, headers=admin_headers)).json()["id"]
    assert (await client.delete(f"{BASE}/{app_id}", headers=admin_headers)).status_code == 204
    active = await client.get(BASE, headers=admin_headers)
    assert active.json() == []
    everything = await client.get(f"{BASE}?include_inactive=true", headers=admin_headers)
    assert [a["is_active"] for a in everything.json()] == [False]
