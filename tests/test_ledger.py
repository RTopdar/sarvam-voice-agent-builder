from datetime import date
from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.config import Settings
from vap.models import Agent, AgentRun, App, Conversation, UsageEvent, User
from vap.models.enums import Channel, Stage, TurnKind
from vap.models.price import Price
from vap.seed.prices import seed_prices
from vap.services.ledger_service import (
    Units,
    UsageRecord,
    compute_cost,
    record_usage,
    sum_cost,
)
from vap.services.price_service import active_price_rows, active_prices

PAID_DAY = date(2026, 12, 6)


async def _rates(session: AsyncSession, model: str, on: date = PAID_DAY, tier: str = "pay_as_you_go"):  # noqa: ANN202
    await seed_prices(session)
    return await active_prices(session, model, on, tier)


async def test_llm_cost_cached_tokens_billed_at_cached_rate(session: AsyncSession) -> None:
    rates = await _rates(session, "sarvam-105b")
    cost = compute_cost(Stage.llm, Units(input_tokens=1000, cached_tokens=400, output_tokens=50), rates)
    expected = 600 * Decimal("0.00001") + 400 * Decimal("0.00000025") + 50 * Decimal("0.000025")
    assert cost == expected


async def test_reasoning_tokens_not_billed_twice(session: AsyncSession) -> None:
    rates = await _rates(session, "sarvam-105b")
    with_reasoning = compute_cost(Stage.llm, Units(output_tokens=300, reasoning_tokens=290), rates)
    assert with_reasoning == compute_cost(Stage.llm, Units(output_tokens=300), rates)


async def test_stt_cost_from_audio_ms(session: AsyncSession) -> None:
    rates = await _rates(session, "saaras")
    cost = compute_cost(Stage.stt, Units(audio_ms=1500), rates)
    assert cost == Decimal("1.5") * (Decimal("0.49") / 60).quantize(Decimal("0.00000001"))


async def test_tts_cost_per_char(session: AsyncSession) -> None:
    rates = await _rates(session, "bulbul:v4-flash")
    assert compute_cost(Stage.tts, Units(chars=1000), rates) == Decimal("2.000")


def test_unknown_price_gives_none_not_zero() -> None:
    assert compute_cost(Stage.llm, Units(input_tokens=10), {}) is None
    assert compute_cost(Stage.tts, Units(chars=10), {}) is None
    assert compute_cost(Stage.stt, Units(audio_ms=10), {}) is None


async def test_sarvam_105b_unpriced_after_2026_12_31(session: AsyncSession) -> None:
    await seed_prices(session)
    rows = await active_price_rows(session, "sarvam-105b", date(2027, 1, 1), "pay_as_you_go")
    assert rows == {}
    assert compute_cost(Stage.llm, Units(input_tokens=5), {u: r.inr_per_unit for u, r in rows.items()}) is None


async def _turn(session: AsyncSession) -> AgentRun:
    app = App(name="One", slug="one")
    user = User(email="a@example.com", hashed_password="x")  # noqa: S106
    session.add_all([app, user])
    await session.flush()
    agent = Agent(app_id=app.id, name="A", slug="a", description="d", instructions="i")
    session.add(agent)
    await session.flush()
    conv = Conversation(
        user_id=user.id,
        app_id=app.id,
        entry_agent_id=agent.id,
        active_agent_id=agent.id,
        caller_ref="c",
        channel=Channel.voice,
    )
    session.add(conv)
    await session.flush()
    run = AgentRun(conversation_id=conv.id, agent_id=agent.id, index=0, kind=TurnKind.caller)
    session.add(run)
    await session.flush()
    return run


def _rec(run: AgentRun, stage: Stage, model: str, units: Units) -> UsageRecord:
    return UsageRecord(
        conversation_id=run.conversation_id,
        run_id=run.id,
        agent_id=run.agent_id,
        stage=stage,
        model_id=model,
        units=units,
        estimated=True,
    )


async def test_usage_cost_decimal_roundtrip(session: AsyncSession) -> None:
    await seed_prices(session)
    run = await _turn(session)
    event = await record_usage(session, Settings(), _rec(run, Stage.tts, "bulbul:v4-flash", Units(chars=123)))
    event_id = event.id
    await session.commit()
    session.expire_all()
    reloaded = await session.get(UsageEvent, event_id)
    assert reloaded is not None
    assert reloaded.cost_inr == Decimal("0.246")
    assert reloaded.chars == 123
    assert reloaded.estimated is True


async def test_stt_model_maps_to_price_row(session: AsyncSession) -> None:
    await seed_prices(session)
    run = await _turn(session)
    event = await record_usage(session, Settings(), _rec(run, Stage.stt, "saaras:v4", Units(audio_ms=1500)))
    assert event.model_id == "saaras:v4"
    assert event.cost_inr is not None


async def test_price_ids_pinned_so_later_edit_keeps_cost(session: AsyncSession) -> None:
    await seed_prices(session)
    run = await _turn(session)
    event = await record_usage(session, Settings(), _rec(run, Stage.tts, "bulbul:v4-flash", Units(chars=1000)))
    assert len(event.price_ids) == 1
    price = await session.get(Price, UUID(event.price_ids[0]))
    assert price is not None
    price.inr_per_unit = Decimal("9")
    await session.commit()
    assert event.cost_inr == Decimal("2.000")


async def test_plan_tier_from_settings(session: AsyncSession) -> None:
    await seed_prices(session)
    run = await _turn(session)
    event = await record_usage(
        session, Settings(sarvam_plan_tier="pro"), _rec(run, Stage.stt, "saaras:v4", Units(audio_ms=60_000))
    )
    assert event.cost_inr == (Decimal("0.45") / 60).quantize(Decimal("0.00000001")) * 60


async def test_unpriced_event_has_none_cost(session: AsyncSession) -> None:
    run = await _turn(session)  # no seed
    event = await record_usage(session, Settings(), _rec(run, Stage.llm, "sarvam-105b", Units(input_tokens=5)))
    assert event.cost_inr is None
    assert event.price_ids == []


async def test_record_usage_rejects_non_billable_stage(session: AsyncSession) -> None:
    run = await _turn(session)
    with pytest.raises(ValueError, match="stage"):
        await record_usage(session, Settings(), _rec(run, Stage.eos, "x", Units()))


async def test_sum_cost_none_if_any_unpriced(session: AsyncSession) -> None:
    await seed_prices(session)
    run = await _turn(session)
    priced = await record_usage(session, Settings(), _rec(run, Stage.tts, "bulbul:v4-flash", Units(chars=500)))
    unpriced = await record_usage(session, Settings(), _rec(run, Stage.llm, "nope", Units(input_tokens=1)))
    assert sum_cost([priced]) == Decimal("1.000")
    assert sum_cost([priced, unpriced]) is None
    assert sum_cost([]) == Decimal(0)
