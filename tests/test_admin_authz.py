import uuid

import pytest
from httpx import AsyncClient

from vap.core.config import get_settings
from vap.main import create_app

ADMIN_PREFIX = "/api/v1/admin"
# openapi lists every route, including ones nested in included routers
ADMIN_ROUTES = [
    (method.upper(), path)
    for path, item in create_app(get_settings()).openapi()["paths"].items()
    if path.startswith(ADMIN_PREFIX)
    for method in item
    if method not in {"head", "options"}
]


USER_ADMIN_ROUTES = [
    (method.upper(), path)
    for path, item in create_app(get_settings()).openapi()["paths"].items()
    if path.startswith("/api/v1/users/{")
    for method in item
]


def _url(path: str) -> str:
    # replaces every {param}; random UUID so nothing resolves to a real row
    parts = [str(uuid.uuid4()) if p.startswith("{") else p for p in path.split("/")]
    return "/".join(parts)


def test_admin_routes_are_enumerated() -> None:
    assert len(ADMIN_ROUTES) > 10


@pytest.mark.parametrize(("method", "path"), ADMIN_ROUTES)
async def test_admin_route_requires_superuser(
    client: AsyncClient, user_headers: dict[str, str], method: str, path: str
) -> None:
    url = _url(path)
    assert (await client.request(method, url)).status_code == 401
    assert (await client.request(method, url, headers=user_headers)).status_code == 403


def test_user_admin_routes_are_enumerated() -> None:
    assert {m for m, _ in USER_ADMIN_ROUTES} == {"GET", "PATCH", "DELETE"}


@pytest.mark.parametrize(("method", "path"), USER_ADMIN_ROUTES)
async def test_user_by_id_route_requires_superuser(
    client: AsyncClient, user_headers: dict[str, str], method: str, path: str
) -> None:
    url = _url(path)
    body = {"full_name": "x"} if method == "PATCH" else None
    assert (await client.request(method, url, json=body)).status_code == 401
    assert (await client.request(method, url, json=body, headers=user_headers)).status_code == 403
