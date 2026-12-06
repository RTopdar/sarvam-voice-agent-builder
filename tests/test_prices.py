from datetime import date
from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from vap.cli import _seed_prices
from vap.models.enums import PriceUnit
from vap.models.price import Price
from vap.repositories import prices as repo
from vap.seed.prices import SEED_PRICES, seed_prices
from vap.services.price_service import active_prices

BASE = "/api/v1/admin/prices"
PAID_DAY = date(2026, 12, 6)
PRICE = {
    "model_id": "m-test",
    "unit": "token_in",
    "plan_tier": "pro",
    "inr_per_unit": "1.5",
    "effective_from": "2026-01-01",
}
TIERS = ("pay_as_you_go", "pro", "growth", "business")


async def test_seed_is_idempotent(session: AsyncSession) -> None:
    assert await seed_prices(session) == len(SEED_PRICES)
    assert await seed_prices(session) == 0


async def test_seed_values(session: AsyncSession) -> None:
    await seed_prices(session)
    chat = await active_prices(session, "sarvam-105b", PAID_DAY, "pay_as_you_go")
    assert chat[PriceUnit.token_in] == Decimal("0.00001")
    assert chat[PriceUnit.token_cached] == Decimal("0.00000025")
    assert chat[PriceUnit.token_out] == Decimal("0.000025")
    v4 = await active_prices(session, "bulbul:v4-flash", PAID_DAY, "pay_as_you_go")
    assert v4[PriceUnit.tts_char] == Decimal("0.002")
    stt = await active_prices(session, "saaras", PAID_DAY, "pay_as_you_go")
    assert stt[PriceUnit.stt_second] == (Decimal("0.49") / 60).quantize(Decimal("0.00000001"))


async def test_chat_rows_exist_for_all_plan_tiers(session: AsyncSession) -> None:
    await seed_prices(session)
    for tier in TIERS:
        prices = await active_prices(session, "sarvam-105b", PAID_DAY, tier)
        assert set(prices) == {PriceUnit.token_in, PriceUnit.token_cached, PriceUnit.token_out}


async def test_no_v4_flash_business_row(session: AsyncSession) -> None:
    await seed_prices(session)
    assert await active_prices(session, "bulbul:v4-flash", PAID_DAY, "business") == {}


async def test_active_prices_respects_effective_to(session: AsyncSession) -> None:
    await seed_prices(session)
    assert len(await active_prices(session, "sarvam-105b", date(2026, 12, 31), "pro")) == 3
    assert await active_prices(session, "sarvam-105b", date(2027, 1, 1), "pro") == {}


async def test_active_prices_latest_effective_from_wins(session: AsyncSession) -> None:
    session.add_all(
        [
            _row(effective_from=date(2026, 1, 1), value="1"),
            _row(effective_from=date(2026, 6, 1), value="2"),
        ]
    )
    await session.commit()
    prices = await active_prices(session, "m-test", date(2026, 7, 1), "pro")
    assert prices[PriceUnit.token_in] == Decimal("2")


async def test_seed_cli_inserts_rows(session_factory: async_sessionmaker[AsyncSession]) -> None:
    assert await _seed_prices(session_factory) == len(SEED_PRICES)
    async with session_factory() as session:
        assert len(await repo.list_prices(session, None, None, None)) == len(SEED_PRICES)


async def test_price_api_admin_only(client: AsyncClient, user_headers: dict) -> None:
    assert (await client.get(BASE)).status_code == 401
    assert (await client.get(BASE, headers=user_headers)).status_code == 403


async def test_create_and_list_filtered(client: AsyncClient, admin_headers: dict) -> None:
    created = await client.post(BASE, json=PRICE, headers=admin_headers)
    assert created.status_code == 201
    assert created.json()["inr_per_unit"] == "1.5"
    listed = await client.get(BASE, params={"model_id": "m-test", "plan_tier": "pro"}, headers=admin_headers)
    assert [row["id"] for row in listed.json()] == [created.json()["id"]]


async def test_overlapping_effective_from_duplicate_409(client: AsyncClient, admin_headers: dict) -> None:
    assert (await client.post(BASE, json=PRICE, headers=admin_headers)).status_code == 201
    assert (await client.post(BASE, json=PRICE, headers=admin_headers)).status_code == 409


async def test_effective_to_before_from_422(client: AsyncClient, admin_headers: dict) -> None:
    body = {**PRICE, "effective_to": "2025-12-31"}
    assert (await client.post(BASE, json=body, headers=admin_headers)).status_code == 422


async def test_inr_per_unit_bounds_422(client: AsyncClient, admin_headers: dict) -> None:
    negative = await client.post(BASE, json={**PRICE, "inr_per_unit": "-0.1"}, headers=admin_headers)
    too_big = await client.post(BASE, json={**PRICE, "inr_per_unit": 1000.01}, headers=admin_headers)
    assert negative.status_code == 422
    assert too_big.status_code == 422


async def test_patch_updates_value(client: AsyncClient, admin_headers: dict) -> None:
    price_id = (await client.post(BASE, json=PRICE, headers=admin_headers)).json()["id"]
    r = await client.patch(f"{BASE}/{price_id}", json={"inr_per_unit": "2.25"}, headers=admin_headers)
    assert r.status_code == 200
    assert Decimal(r.json()["inr_per_unit"]) == Decimal("2.25")


async def test_patch_unknown_404(client: AsyncClient, admin_headers: dict) -> None:
    unknown = "00000000-0000-7000-8000-000000000000"
    r = await client.patch(f"{BASE}/{unknown}", json={"source_note": "x"}, headers=admin_headers)
    assert r.status_code == 404


async def test_empty_patch_422(client: AsyncClient, admin_headers: dict) -> None:
    price_id = (await client.post(BASE, json=PRICE, headers=admin_headers)).json()["id"]
    assert (await client.patch(f"{BASE}/{price_id}", json={}, headers=admin_headers)).status_code == 422


async def test_patch_effective_to_before_from_422(client: AsyncClient, admin_headers: dict) -> None:
    price_id = (await client.post(BASE, json=PRICE, headers=admin_headers)).json()["id"]
    r = await client.patch(f"{BASE}/{price_id}", json={"effective_to": "2025-01-01"}, headers=admin_headers)
    assert r.status_code == 422


def _row(effective_from: date, value: str) -> Price:
    return Price(
        model_id="m-test",
        unit=PriceUnit.token_in,
        plan_tier="pro",
        inr_per_unit=Decimal(value),
        effective_from=effective_from,
    )


async def test_inr_per_unit_nine_decimals_422(client: AsyncClient, admin_headers: dict) -> None:
    r = await client.post(BASE, json={**PRICE, "inr_per_unit": "0.123456789"}, headers=admin_headers)
    assert r.status_code == 422
    ok = await client.post(BASE, json={**PRICE, "inr_per_unit": "0.12345678"}, headers=admin_headers)
    assert ok.status_code == 201
