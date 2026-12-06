from uuid import UUID

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from vap.models.agent import Agent
from vap.models.app import App

BASE = "/api/v1/admin/templates"
PAYLOAD = {"name": "greeter", "kind": "instructions", "body": "Greet the caller warmly."}


async def test_admin_creates_and_lists_template(client: AsyncClient, admin_headers: dict) -> None:
    created = await client.post(BASE, json=PAYLOAD, headers=admin_headers)
    assert created.status_code == 201
    listed = await client.get(BASE, headers=admin_headers)
    assert [t["name"] for t in listed.json()] == ["greeter"]


async def test_duplicate_template_name_409(client: AsyncClient, admin_headers: dict) -> None:
    await client.post(BASE, json=PAYLOAD, headers=admin_headers)
    r = await client.post(BASE, json=PAYLOAD, headers=admin_headers)
    assert r.status_code == 409


async def test_regular_user_gets_403(client: AsyncClient, user_headers: dict) -> None:
    assert (await client.get(BASE, headers=user_headers)).status_code == 403


async def test_no_token_gets_401(client: AsyncClient) -> None:
    assert (await client.get(BASE)).status_code == 401


async def test_delete_template_204(client: AsyncClient, admin_headers: dict) -> None:
    template_id = (await client.post(BASE, json=PAYLOAD, headers=admin_headers)).json()["id"]
    assert (await client.delete(f"{BASE}/{template_id}", headers=admin_headers)).status_code == 204
    assert (await client.delete(f"{BASE}/{template_id}", headers=admin_headers)).status_code == 404


async def test_template_body_devanagari_roundtrip(client: AsyncClient, admin_headers: dict) -> None:
    hindi = "नमस्ते! आप कैसे हैं? मैं आपकी कैसे मदद कर सकती हूँ।"
    created = await client.post(BASE, json={**PAYLOAD, "body": hindi}, headers=admin_headers)
    template_id = created.json()["id"]
    fetched = await client.get(f"{BASE}/{template_id}", headers=admin_headers)
    assert fetched.json()["body"] == hindi


async def test_patch_updates_and_rejects_empty(client: AsyncClient, admin_headers: dict) -> None:
    template_id = (await client.post(BASE, json=PAYLOAD, headers=admin_headers)).json()["id"]
    r = await client.patch(f"{BASE}/{template_id}", json={}, headers=admin_headers)
    assert r.status_code == 422
    r = await client.patch(
        f"{BASE}/{template_id}", json={"description": "new"}, headers=admin_headers
    )
    assert r.json()["description"] == "new"


async def test_delete_template_keeps_agent_and_nulls_source(
    client: AsyncClient, admin_headers: dict, session: AsyncSession
) -> None:
    template_id = (await client.post(BASE, json=PAYLOAD, headers=admin_headers)).json()["id"]
    app = App(name="Demo", slug="demo")
    session.add(app)
    await session.commit()
    agent = Agent(
        app_id=app.id,
        name="Greeter",
        slug="greeter",
        description="",
        instructions="Greet the caller warmly.",
        source_template_id=UUID(template_id),
    )
    session.add(agent)
    await session.commit()

    assert (await client.delete(f"{BASE}/{template_id}", headers=admin_headers)).status_code == 204
    await session.refresh(agent)
    assert agent.source_template_id is None
