from collections.abc import AsyncIterator

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import IntegrityError, NoResultFound, OperationalError

from vap.core.config import get_settings
from vap.core.errors import error_envelope
from vap.main import create_app

ENVELOPE_KEYS = {"code", "message", "retryable", "request_id"}


class _Orig(Exception):
    def __init__(self, text: str, pgcode: str | None = None) -> None:
        super().__init__(text)
        self.pgcode = pgcode


def _raiser(exc: BaseException):  # noqa: ANN202
    async def route() -> None:
        raise exc

    return route


@pytest.fixture
async def boom() -> AsyncIterator[tuple[object, AsyncClient]]:
    app = create_app(get_settings())
    app.state.settings = get_settings()
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://t") as c:
        yield app, c


def test_error_envelope_shape() -> None:
    body = error_envelope("x", "msg", retryable=True, request_id="r1")
    assert body == {"error": {"code": "x", "message": "msg", "retryable": True, "request_id": "r1"}}


@pytest.mark.parametrize(
    ("exc", "status", "code", "retry_after"),
    [
        (OperationalError("s", {}, _Orig("conn lost")), 503, "service_unavailable", "2"),
        (IntegrityError("s", {}, _Orig("x", "40001")), 503, "service_unavailable", "2"),
        (IntegrityError("s", {}, _Orig("dup", "23505")), 409, "conflict", None),
        (IntegrityError("s", {}, _Orig("fk", "23503")), 409, "in_use", None),
        (IntegrityError("s", {}, _Orig("chk", "23514")), 422, "invalid_value", None),
        (NoResultFound(), 404, "not_found", None),
        (HTTPException(418, "teapot"), 418, "error", None),
        (RuntimeError("secret internals"), 500, "internal_error", None),
        (HTTPException(503, "Tokenizer unavailable"), 503, "service_unavailable", None),
    ],
)
async def test_handlers_return_envelope(boom, exc, status, code, retry_after) -> None:  # noqa: ANN001
    app, c = boom
    app.add_api_route("/boom", _raiser(exc))
    r = await c.get("/boom", headers={"x-request-id": "rid-1"})
    body = r.json()
    assert r.status_code == status
    assert set(body["error"]) == ENVELOPE_KEYS
    assert body["error"]["code"] == code
    assert body["error"]["request_id"] == "rid-1"
    assert body["error"]["retryable"] is (status == 503)
    assert body["detail"] == body["error"]["message"]
    assert r.headers.get("retry-after") == retry_after
    assert "secret internals" not in r.text


async def test_validation_error_lists_fields_and_keeps_detail(client: AsyncClient) -> None:
    r = await client.post("/api/v1/auth/login", data={})
    body = r.json()
    assert r.status_code == 422
    assert body["error"]["code"] == "validation_error"
    assert "username" in body["error"]["message"]
    assert isinstance(body["detail"], list)


PRICE = {
    "model_id": "m", "plan_tier": "pro", "unit": "token_in", "inr_per_unit": "0.5",
    "effective_from": "2026-01-01",
}  # fmt: skip


@pytest.mark.parametrize(
    ("exc", "status", "code"),
    [
        (IntegrityError("s", {}, _Orig("weird", "23000")), 409, "conflict"),
        (OperationalError("s", {}, _Orig("server closed the connection")), 503, "service_unavailable"),
    ],
)
async def test_admin_endpoint_db_failure_never_bare_500(
    client: AsyncClient, admin_headers: dict, monkeypatch: pytest.MonkeyPatch, exc, status, code  # noqa: ANN001
) -> None:
    async def failing_commit(_self: object) -> None:
        raise exc

    monkeypatch.setattr("sqlalchemy.ext.asyncio.AsyncSession.commit", failing_commit)
    r = await client.post("/api/v1/admin/prices", json=PRICE, headers=admin_headers)
    assert r.status_code == status
    assert r.json()["error"]["code"] == code


@pytest.mark.parametrize("bad", ["a" * 65, "has space", "semi;colon", ""])
@pytest.mark.parametrize("path", ["/nope", "/boom"])
async def test_unsafe_request_id_is_replaced(boom, bad: str, path: str) -> None:  # noqa: ANN001
    app, c = boom
    app.add_api_route("/boom", _raiser(RuntimeError("x")))
    r = await c.get(path, headers={"x-request-id": bad})
    rid = r.json()["error"]["request_id"] if path == "/boom" else r.headers["x-request-id"]
    assert rid != bad and len(rid) == 32


async def test_safe_request_id_is_echoed(boom) -> None:  # noqa: ANN001
    _, c = boom
    rid = "Ab.9_-" + "x" * 58
    assert (await c.get("/nope", headers={"x-request-id": rid})).headers["x-request-id"] == rid
