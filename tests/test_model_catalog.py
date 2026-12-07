import asyncio
import json
from datetime import UTC, date, datetime, tzinfo
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.config import get_settings
from vap.models.enums import PriceUnit
from vap.seed.prices import seed_prices
from vap.services import model_catalog
from vap.services.model_catalog import CatalogUnavailable, ModelCatalog, list_options

PAYLOAD = json.loads((Path(__file__).parent / "fixtures" / "sarvam_models_v2.json").read_text())
URL = "/api/v1/admin/models"


class Upstream:
    def __init__(self, body: object = PAYLOAD, status: int = 200) -> None:
        self.calls = 0
        self.body = body
        self.status = status
        self.delay = 0.0

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1
        if self.delay:
            await asyncio.sleep(self.delay)
        if isinstance(self.body, bytes):
            return httpx.Response(self.status, content=self.body)
        return httpx.Response(self.status, json=self.body)


def make(upstream: Upstream, clock: object = None) -> ModelCatalog:
    client = httpx.AsyncClient(transport=httpx.MockTransport(upstream))
    return ModelCatalog(client, **({"clock": clock} if clock else {}))  # type: ignore[arg-type]


def ids(models: list) -> list[str]:  # type: ignore[type-arg]
    return [m.id for m in models]


async def test_filters_to_chat_with_tools() -> None:
    result = await make(Upstream()).get()
    assert ids(result.models) == [
        "sarvam-105b-conversations", "sarvam-105b", "deepseekv4-pro", "qwen38-27b"
    ]


async def test_cache_ttl_avoids_second_call() -> None:
    up = Upstream()
    catalog = make(up)
    await catalog.get()
    await catalog.get()
    assert up.calls == 1


async def test_refresh_bypasses_cache() -> None:
    up = Upstream()
    catalog = make(up)
    await catalog.get()
    await catalog.get(refresh=True)
    assert up.calls == 2


async def test_ttl_expiry_refetches() -> None:
    now = [0.0]
    up = Upstream()
    catalog = make(up, clock=lambda: now[0])
    await catalog.get()
    now[0] = 301
    await catalog.get()
    assert up.calls == 2


async def test_upstream_failure_serves_stale() -> None:
    up = Upstream()
    catalog = make(up)
    await catalog.get()
    up.status = 500
    result = await catalog.get(refresh=True)
    assert result.stale is True
    assert len(result.models) == 4


async def test_upstream_failure_no_cache_raises_and_route_502(
    client: AsyncClient, admin_headers: dict[str, str]
) -> None:
    with pytest.raises(CatalogUnavailable):
        await make(Upstream(status=503)).get()
    r = await client.get(URL, headers=admin_headers)
    assert r.status_code == 502
    assert r.json()["detail"] == "Sarvam model list unavailable"


async def test_concurrent_gets_single_upstream_call() -> None:
    up = Upstream()
    up.delay = 0.05
    catalog = make(up)
    await asyncio.gather(*(catalog.get() for _ in range(5)))
    assert up.calls == 1


async def test_garbage_json_treated_as_failure() -> None:
    with pytest.raises(CatalogUnavailable):
        await make(Upstream(body=b"<html>nope")).get()


async def test_missing_optional_fields_tolerated() -> None:
    body = {"data": [{"id": "bare", "type": "chat", "supports_tools": True}]}
    (model,) = (await make(Upstream(body=body)).get()).models
    assert model.reasoning is None
    assert model.default_parameters == {}


async def options(session: AsyncSession) -> dict[str, object]:
    result = await list_options(session, make(Upstream()), get_settings(), refresh=False)
    return {o.id: o for o in result}


async def test_reasoning_model_gets_warning(session: AsyncSession) -> None:
    opt = (await options(session))["sarvam-105b"]
    assert opt.warnings == [  # type: ignore[attr-defined]
        "Reasoning is on by default: reasoning tokens are billed as output and add thinking time."
    ]


async def test_conversations_model_has_no_warning(session: AsyncSession) -> None:
    assert (await options(session))["sarvam-105b-conversations"].warnings == []  # type: ignore[attr-defined]


async def test_beta_provisioned_warnings(session: AsyncSession) -> None:
    opt = (await options(session))["deepseekv4-pro"]
    assert opt.warnings == ["Beta model", "Provisioned throughput required"]  # type: ignore[attr-defined]


async def test_unpriced_model_price_known_false(session: AsyncSession) -> None:
    opt = (await options(session))["deepseekv4-pro"]
    assert opt.price_known is False  # type: ignore[attr-defined]


async def test_priced_model_price_known_true(session: AsyncSession) -> None:
    await seed_prices(session)
    opt = (await options(session))["sarvam-105b-conversations"]
    assert opt.price_known is True  # type: ignore[attr-defined]
    assert {PriceUnit.token_in, PriceUnit.token_out} <= set(opt.prices)  # type: ignore[attr-defined]


async def test_models_route_admin_only(
    client: AsyncClient, admin_headers: dict[str, str], user_headers: dict[str, str]
) -> None:
    app: FastAPI = client._transport.app  # type: ignore[attr-defined]  # noqa: SLF001
    app.state.model_catalog = make(Upstream())
    assert (await client.get(URL)).status_code == 401
    assert (await client.get(URL, headers=user_headers)).status_code == 403
    r = await client.get(URL, headers=admin_headers)
    assert r.status_code == 200
    assert len(r.json()) == 4
    assert r.json()[0]["stale"] is False


@pytest.mark.parametrize("body", [{"object": "list"}, [], "x", None])
async def test_payload_without_data_treated_as_failure(body: object) -> None:
    with pytest.raises(CatalogUnavailable):
        await make(Upstream(body=body)).get()
    up = Upstream()
    catalog = make(up)
    await catalog.get()
    up.body = body
    assert (await catalog.get(refresh=True)).stale is True


async def test_all_entries_malformed_does_not_overwrite_good_cache() -> None:
    up = Upstream()
    catalog = make(up)
    await catalog.get()
    up.body = {"data": [{"type": "chat", "supports_tools": True}]}  # no id
    result = await catalog.get(refresh=True)
    assert result.stale is True
    assert len(result.models) == 4
    with pytest.raises(CatalogUnavailable):
        await make(Upstream(body=up.body)).get()


@pytest.fixture
def _fast_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    from tenacity import wait_none

    monkeypatch.setattr(ModelCatalog._fetch.retry, "wait", wait_none())  # type: ignore[attr-defined]  # noqa: SLF001


@pytest.mark.usefixtures("_fast_retry")
async def test_fetch_retries_once_on_5xx_then_succeeds() -> None:
    upstream = Upstream()
    responses = iter([httpx.Response(503), httpx.Response(200, json=PAYLOAD)])

    async def flaky(request: httpx.Request) -> httpx.Response:
        upstream.calls += 1
        return next(responses)

    catalog = ModelCatalog(httpx.AsyncClient(transport=httpx.MockTransport(flaky)))
    assert (await catalog.get()).stale is False
    assert upstream.calls == 2


@pytest.mark.usefixtures("_fast_retry")
async def test_fetch_retries_transport_error_then_serves_stale_cache() -> None:
    upstream = Upstream()
    now = [0.0]
    catalog = make(upstream, clock=lambda: now[0])
    await catalog.get()
    calls = upstream.calls

    async def down(request: httpx.Request) -> httpx.Response:
        upstream.calls += 1
        raise httpx.ConnectError("down")

    catalog._client = httpx.AsyncClient(transport=httpx.MockTransport(down))  # noqa: SLF001
    now[0] = 10_000
    assert (await catalog.get()).stale is True
    assert upstream.calls - calls == 2


@pytest.mark.usefixtures("_fast_retry")
async def test_fetch_does_not_retry_4xx() -> None:
    upstream = Upstream(status=404, body={})
    with pytest.raises(CatalogUnavailable):
        await make(upstream).get()
    assert upstream.calls == 1


async def test_prices_are_looked_up_on_the_utc_date(monkeypatch: pytest.MonkeyPatch) -> None:
    class Clock(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> "Clock":
            assert tz is UTC
            return cls(2030, 1, 2, tzinfo=UTC)

    days: list[date] = []

    async def spy(_session: object, _model: str, day: date, _tier: str) -> dict:  # type: ignore[type-arg]
        days.append(day)
        return {}

    monkeypatch.setattr(model_catalog, "datetime", Clock, raising=False)
    monkeypatch.setattr(model_catalog, "active_prices", spy)
    await list_options(None, make(Upstream()), get_settings(), False)  # type: ignore[arg-type]
    assert set(days) == {date(2030, 1, 2)}
