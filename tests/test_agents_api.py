import pytest
from httpx import AsyncClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from vap.models.agent import Agent

ADMIN = "/api/v1/admin"
UNKNOWN = "00000000-0000-7000-8000-000000000000"


@pytest.fixture
async def app_id(client: AsyncClient, admin_headers: dict) -> str:
    r = await client.post(f"{ADMIN}/apps", json={"name": "Demo", "slug": "demo-app"}, headers=admin_headers)
    return r.json()["id"]


async def _create(client: AsyncClient, headers: dict, app_id: str, slug: str = "helper", **extra: object):  # noqa: ANN202
    body = {"name": slug.title(), "slug": slug, "instructions": "Help.", **extra}
    return await client.post(f"{ADMIN}/apps/{app_id}/agents", json=body, headers=headers)


async def _template(client: AsyncClient, headers: dict, kind: str, body: str, name: str) -> str:
    r = await client.post(f"{ADMIN}/templates", json={"name": name, "kind": kind, "body": body}, headers=headers)
    return r.json()["id"]


async def test_create_orchestrator_sets_app_pointer(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    agent = (await _create(client, admin_headers, app_id, is_orchestrator=True)).json()
    app = (await client.get(f"{ADMIN}/apps/{app_id}", headers=admin_headers)).json()
    assert app["orchestrator_agent_id"] == agent["id"]
    assert app["ready"] is True


async def test_second_orchestrator_409(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    await _create(client, admin_headers, app_id, is_orchestrator=True)
    first = (await client.get(f"{ADMIN}/apps/{app_id}/agents", headers=admin_headers)).json()[0]
    r = await _create(client, admin_headers, app_id, "second", is_orchestrator=True)
    assert r.status_code == 409
    agents = (await client.get(f"{ADMIN}/apps/{app_id}/agents", headers=admin_headers)).json()
    assert [a["id"] for a in agents if a["is_orchestrator"]] == [first["id"]]
    app = (await client.get(f"{ADMIN}/apps/{app_id}", headers=admin_headers)).json()
    assert app["orchestrator_agent_id"] == first["id"]


async def test_delete_orchestrator_409(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    agent = (await _create(client, admin_headers, app_id, is_orchestrator=True)).json()
    other = (await _create(client, admin_headers, app_id, "other")).json()
    assert (await client.delete(f"{ADMIN}/agents/{agent['id']}", headers=admin_headers)).status_code == 409
    kept = (await client.get(f"{ADMIN}/agents/{agent['id']}", headers=admin_headers)).json()
    assert (kept["is_active"], kept["is_orchestrator"]) == (True, True)
    app = (await client.get(f"{ADMIN}/apps/{app_id}", headers=admin_headers)).json()
    assert app["orchestrator_agent_id"] == agent["id"]
    assert (await client.delete(f"{ADMIN}/agents/{other['id']}", headers=admin_headers)).status_code == 204
    listed = await client.get(f"{ADMIN}/apps/{app_id}/agents", headers=admin_headers)
    assert [a["slug"] for a in listed.json()] == ["helper"]
    everything = await client.get(
        f"{ADMIN}/apps/{app_id}/agents?include_inactive=true", headers=admin_headers
    )
    assert len(everything.json()) == 2


async def test_slug_unique_per_app_but_reusable_in_other_app(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    assert (await _create(client, admin_headers, app_id)).status_code == 201
    assert (await _create(client, admin_headers, app_id)).status_code == 409
    other = (await client.post(f"{ADMIN}/apps", json={"name": "O", "slug": "other-app"}, headers=admin_headers)).json()
    assert (await _create(client, admin_headers, other["id"])).status_code == 201


async def test_template_copy_is_snapshot(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    tid = await _template(client, admin_headers, "instructions", "Be kind.", "kind")
    tone_id = await _template(client, admin_headers, "tone", "Warm.", "warm")
    body = {"name": "A", "slug": "agent-a", "instructions_template_id": tid, "tone_template_id": tone_id}
    agent = (await client.post(f"{ADMIN}/apps/{app_id}/agents", json=body, headers=admin_headers)).json()
    assert (agent["instructions"], agent["tone"], agent["source_template_id"]) == ("Be kind.", "Warm.", tid)

    await client.patch(f"{ADMIN}/templates/{tid}", json={"body": "Changed."}, headers=admin_headers)
    await client.delete(f"{ADMIN}/templates/{tid}", headers=admin_headers)
    fetched = (await client.get(f"{ADMIN}/agents/{agent['id']}", headers=admin_headers)).json()
    assert fetched["instructions"] == "Be kind."
    assert fetched["source_template_id"] is None


async def test_explicit_instructions_win_over_template(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    tid = await _template(client, admin_headers, "instructions", "From template.", "t1")
    agent = (await _create(client, admin_headers, app_id, instructions="Mine.", instructions_template_id=tid)).json()
    assert agent["instructions"] == "Mine."
    assert agent["source_template_id"] is None


async def test_template_kind_mismatch_rejected(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    tone_id = await _template(client, admin_headers, "tone", "Warm.", "warm")
    r = await _create(client, admin_headers, app_id, instructions="", instructions_template_id=tone_id)
    assert r.status_code == 422


async def test_unknown_template_404(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    r = await _create(client, admin_headers, app_id, instructions="", instructions_template_id=UNKNOWN)
    assert r.status_code == 404


async def test_version_bumps_only_on_prompt_fields(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    agent = (await _create(client, admin_headers, app_id)).json()
    url = f"{ADMIN}/agents/{agent['id']}"
    renamed = await client.patch(url, json={"name": "Renamed"}, headers=admin_headers)
    assert renamed.json()["version"] == 1
    toned = await client.patch(url, json={"tone": "Formal."}, headers=admin_headers)
    assert toned.json()["version"] == 2


async def test_patch_identical_values_does_not_bump_version(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    agent = (await _create(client, admin_headers, app_id)).json()
    r = await client.patch(
        f"{ADMIN}/agents/{agent['id']}",
        json={"instructions": agent["instructions"], "languages": agent["languages"], "voice": agent["voice"]},
        headers=admin_headers,
    )
    assert r.json()["version"] == 1


async def test_patch_is_orchestrator_rejected_422(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    agent = (await _create(client, admin_headers, app_id)).json()
    r = await client.patch(f"{ADMIN}/agents/{agent['id']}", json={"is_orchestrator": True}, headers=admin_headers)
    assert r.status_code == 422


async def test_instructions_over_limit_422(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    assert (await _create(client, admin_headers, app_id, instructions="x" * 20_001)).status_code == 422
    assert (await _create(client, admin_headers, app_id, "ok-agent", instructions="x" * 20_000)).status_code == 201


async def test_agent_in_unknown_app_404(client: AsyncClient, admin_headers: dict) -> None:
    assert (await _create(client, admin_headers, UNKNOWN)).status_code == 404


async def test_switch_orchestrator_swaps_flags_and_pointer(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    old = (await _create(client, admin_headers, app_id, is_orchestrator=True)).json()
    new = (await _create(client, admin_headers, app_id, "new-one")).json()
    r = await client.post(f"{ADMIN}/apps/{app_id}/orchestrator", json={"agent_id": new["id"]}, headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["is_orchestrator"] is True
    assert (await client.get(f"{ADMIN}/agents/{old['id']}", headers=admin_headers)).json()["is_orchestrator"] is False
    app = (await client.get(f"{ADMIN}/apps/{app_id}", headers=admin_headers)).json()
    assert (app["orchestrator_agent_id"], app["ready"]) == (new["id"], True)
    assert (await client.delete(f"{ADMIN}/agents/{old['id']}", headers=admin_headers)).status_code == 204


async def test_switch_orchestrator_rejects_agent_of_other_app(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    other = (await client.post(f"{ADMIN}/apps", json={"name": "O", "slug": "other-app"}, headers=admin_headers)).json()
    foreign = (await _create(client, admin_headers, other["id"])).json()
    r = await client.post(f"{ADMIN}/apps/{app_id}/orchestrator", json={"agent_id": foreign["id"]}, headers=admin_headers)
    assert r.status_code == 409
    missing = await client.post(f"{ADMIN}/apps/{app_id}/orchestrator", json={"agent_id": UNKNOWN}, headers=admin_headers)
    assert missing.status_code == 404


async def test_switch_orchestrator_rejects_inactive_target(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    agent = (await _create(client, admin_headers, app_id)).json()
    await client.delete(f"{ADMIN}/agents/{agent['id']}", headers=admin_headers)
    r = await client.post(f"{ADMIN}/apps/{app_id}/orchestrator", json={"agent_id": agent["id"]}, headers=admin_headers)
    assert r.status_code == 409


async def test_non_admin_403_on_agents_routes(client: AsyncClient, user_headers: dict) -> None:
    for method, path in [
        ("GET", f"/apps/{UNKNOWN}/agents"),
        ("POST", f"/apps/{UNKNOWN}/agents"),
        ("POST", f"/apps/{UNKNOWN}/orchestrator"),
        ("GET", f"/agents/{UNKNOWN}"),
        ("PATCH", f"/agents/{UNKNOWN}"),
        ("DELETE", f"/agents/{UNKNOWN}"),
    ]:
        r = await client.request(method, ADMIN + path, json={}, headers=user_headers)
        assert r.status_code == 403, (method, path)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("instructions", "New."),
        ("tone", "Formal."),
        ("model_name", "other-model"),
        ("model_params", {"temperature": 0.2}),
        ("languages", ["hi-IN"]),
        ("voice", {"model": "bulbul:v4-flash", "speaker": "simran_en_sales"}),
    ],
)
async def test_version_bumps_for_each_versioned_field(
    client: AsyncClient, admin_headers: dict, app_id: str, field: str, value: object
) -> None:
    agent = (await _create(client, admin_headers, app_id)).json()
    r = await client.patch(f"{ADMIN}/agents/{agent['id']}", json={field: value}, headers=admin_headers)
    assert r.json()["version"] == 2


async def test_patch_identical_model_params_does_not_bump(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    params = {"temperature": 0.5, "max_tokens": 100}
    agent = (await _create(client, admin_headers, app_id, model_params=params)).json()
    r = await client.patch(f"{ADMIN}/agents/{agent['id']}", json={"model_params": params}, headers=admin_headers)
    assert r.json()["version"] == 1


async def test_switch_to_current_orchestrator_is_noop(client: AsyncClient, admin_headers: dict, app_id: str) -> None:
    agent = (await _create(client, admin_headers, app_id, is_orchestrator=True)).json()
    r = await client.post(f"{ADMIN}/apps/{app_id}/orchestrator", json={"agent_id": agent["id"]}, headers=admin_headers)
    assert r.status_code == 200
    app = (await client.get(f"{ADMIN}/apps/{app_id}", headers=admin_headers)).json()
    assert (app["orchestrator_agent_id"], app["ready"]) == (agent["id"], True)


async def test_switch_leaves_exactly_one_active_orchestrator(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    await _create(client, admin_headers, app_id, is_orchestrator=True)
    new = (await _create(client, admin_headers, app_id, "new-one")).json()
    await client.post(f"{ADMIN}/apps/{app_id}/orchestrator", json={"agent_id": new["id"]}, headers=admin_headers)
    agents = (await client.get(f"{ADMIN}/apps/{app_id}/agents", headers=admin_headers)).json()
    assert [a["id"] for a in agents if a["is_orchestrator"] and a["is_active"]] == [new["id"]]


async def test_partial_unique_index_blocks_second_active_orchestrator(
    client: AsyncClient, admin_headers: dict, app_id: str, session: AsyncSession
) -> None:
    from uuid import UUID

    for slug in ("one-agent", "two-agent"):
        session.add(Agent(app_id=UUID(app_id), name=slug, slug=slug, description="", instructions="x", is_orchestrator=True))
    with pytest.raises(IntegrityError):
        await session.commit()


async def test_unknown_template_id_with_explicit_instructions_404(
    client: AsyncClient, admin_headers: dict, app_id: str
) -> None:
    r = await _create(client, admin_headers, app_id, instructions="Mine.", instructions_template_id=UNKNOWN)
    assert r.status_code == 404


async def test_agents_routes_401_without_token(client: AsyncClient) -> None:
    assert (await client.get(f"{ADMIN}/apps/{UNKNOWN}/agents")).status_code == 401
    assert (await client.delete(f"{ADMIN}/agents/{UNKNOWN}")).status_code == 401


async def test_deactivate_agent_rereads_state_under_lock(
    client: AsyncClient, admin_headers: dict, app_id: str, session: AsyncSession
) -> None:
    from uuid import UUID

    from vap.services import agent_service

    await _create(client, admin_headers, app_id, "first")
    second = (await _create(client, admin_headers, app_id, "second")).json()
    stale = await session.get(Agent, UUID(second["id"]))  # cached as a plain, non-orchestrator agent
    assert stale is not None
    sw = await client.post(
        f"{ADMIN}/apps/{app_id}/orchestrator", json={"agent_id": second["id"]}, headers=admin_headers
    )
    assert sw.status_code == 200
    with pytest.raises(agent_service.OrchestratorConflict):
        await agent_service.deactivate_agent(session, UUID(second["id"]))
