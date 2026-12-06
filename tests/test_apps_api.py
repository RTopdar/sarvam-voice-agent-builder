from uuid import UUID

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from vap.models.agent import Agent
from vap.models.app import App

BASE = "/api/v1/admin/apps"
PAYLOAD = {"name": "Demo", "slug": "demo-app"}
UNKNOWN = "00000000-0000-7000-8000-000000000000"


def _agent(app_id: UUID, slug: str, is_orchestrator: bool = False, is_active: bool = True) -> Agent:
    return Agent(
        app_id=app_id,
        name=slug.title(),
        slug=slug,
        description="",
        instructions="Do the thing.",
        is_orchestrator=is_orchestrator,
        is_active=is_active,
    )


async def _point_orchestrator(session: AsyncSession, app_id: UUID, agent: Agent) -> None:
    session.add(agent)
    await session.commit()
    row = await session.get(App, app_id)
    assert row is not None
    row.orchestrator_agent_id = agent.id
    await session.commit()


async def test_create_app_not_ready_until_orchestrator(
    client: AsyncClient, admin_headers: dict, session: AsyncSession
) -> None:
    created = await client.post(BASE, json=PAYLOAD, headers=admin_headers)
    assert created.status_code == 201
    app_id = UUID(created.json()["id"])
    assert created.json()["ready"] is False
    assert created.json()["agent_count"] == 0

    await _point_orchestrator(session, app_id, _agent(app_id, "orchestrator", is_orchestrator=True))

    fetched = await client.get(f"{BASE}/{app_id}", headers=admin_headers)
    assert fetched.json()["ready"] is True
    assert fetched.json()["agent_count"] == 1


async def test_ready_false_when_orchestrator_belongs_to_other_app(
    client: AsyncClient, admin_headers: dict, session: AsyncSession
) -> None:
    app_id = UUID((await client.post(BASE, json=PAYLOAD, headers=admin_headers)).json()["id"])
    other = App(name="Other", slug="other-app")
    session.add(other)
    await session.commit()
    await _point_orchestrator(session, app_id, _agent(other.id, "foreign", is_orchestrator=True))

    assert (await client.get(f"{BASE}/{app_id}", headers=admin_headers)).json()["ready"] is False


async def test_ready_false_when_agent_not_orchestrator(
    client: AsyncClient, admin_headers: dict, session: AsyncSession
) -> None:
    app_id = UUID((await client.post(BASE, json=PAYLOAD, headers=admin_headers)).json()["id"])
    await _point_orchestrator(session, app_id, _agent(app_id, "plain"))

    assert (await client.get(f"{BASE}/{app_id}", headers=admin_headers)).json()["ready"] is False


async def test_ready_false_when_orchestrator_inactive(
    client: AsyncClient, admin_headers: dict, session: AsyncSession
) -> None:
    app_id = UUID((await client.post(BASE, json=PAYLOAD, headers=admin_headers)).json()["id"])
    await _point_orchestrator(
        session, app_id, _agent(app_id, "orchestrator", is_orchestrator=True, is_active=False)
    )

    assert (await client.get(f"{BASE}/{app_id}", headers=admin_headers)).json()["ready"] is False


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
    assert (await client.get(BASE, headers=admin_headers)).json() == []
    everything = await client.get(f"{BASE}?include_inactive=true", headers=admin_headers)
    assert [a["is_active"] for a in everything.json()] == [False]


async def test_patch_orchestrator_agent_id_rejected_422(client: AsyncClient, admin_headers: dict) -> None:
    app_id = (await client.post(BASE, json=PAYLOAD, headers=admin_headers)).json()["id"]
    r = await client.patch(f"{BASE}/{app_id}", json={"orchestrator_agent_id": UNKNOWN}, headers=admin_headers)
    assert r.status_code == 422


async def test_patch_slug_rejected_422(client: AsyncClient, admin_headers: dict) -> None:
    app_id = (await client.post(BASE, json=PAYLOAD, headers=admin_headers)).json()["id"]
    r = await client.patch(f"{BASE}/{app_id}", json={"slug": "new-slug"}, headers=admin_headers)
    assert r.status_code == 422


async def test_empty_patch_422(client: AsyncClient, admin_headers: dict) -> None:
    app_id = (await client.post(BASE, json=PAYLOAD, headers=admin_headers)).json()["id"]
    assert (await client.patch(f"{BASE}/{app_id}", json={}, headers=admin_headers)).status_code == 422


async def test_unknown_app_404(client: AsyncClient, admin_headers: dict) -> None:
    url = f"{BASE}/{UNKNOWN}"
    assert (await client.get(url, headers=admin_headers)).status_code == 404
    assert (await client.patch(url, json={"name": "x"}, headers=admin_headers)).status_code == 404
    assert (await client.delete(url, headers=admin_headers)).status_code == 404


async def test_list_counts_only_active_agents_per_app(
    client: AsyncClient, admin_headers: dict, session: AsyncSession
) -> None:
    first = UUID((await client.post(BASE, json=PAYLOAD, headers=admin_headers)).json()["id"])
    second = UUID(
        (
            await client.post(BASE, json={"name": "Second", "slug": "second-app"}, headers=admin_headers)
        ).json()["id"]
    )
    session.add_all(
        [
            _agent(first, "a"),
            _agent(first, "b"),
            _agent(first, "c", is_active=False),
            _agent(second, "d"),
        ]
    )
    await session.commit()

    listed = (await client.get(BASE, headers=admin_headers)).json()
    counts = {a["id"]: a["agent_count"] for a in listed}
    assert counts == {str(first): 2, str(second): 1}
