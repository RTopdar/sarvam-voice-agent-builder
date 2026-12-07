"""Usage ledger: one row per billable provider call (speech-to-text, LLM, text-to-speech), with its units
and the rupee cost worked out from the price table on that day."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.config import Settings
from vap.core.constants import PRICE_MODEL_ID
from vap.models.enums import PriceUnit, Stage
from vap.models.ledger import UsageEvent
from vap.services.price_service import active_price_rows

# not read anywhere yet; _line_items decides what is billed
BILLABLE_STAGES = (Stage.stt, Stage.llm, Stage.tts)
# speech is measured in milliseconds and priced per second
MS_PER_S = Decimal(1000)


@dataclass
class Units:
    """Quantities one provider call used. Billable fields are priced; reasoning tokens are recorded but
    not billed again.
    """
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    reasoning_tokens: int = 0  # subset of output_tokens; recorded, never billed again
    audio_ms: int = 0
    chars: int = 0


@dataclass
class UsageRecord:
    """One provider call to record. estimated is true when the counts were worked out locally rather than
    reported by the provider.
    """
    conversation_id: UUID
    run_id: UUID
    agent_id: UUID | None
    stage: Stage
    model_id: str
    units: Units
    estimated: bool
    latency_ms: int | None = None
    ttft_ms: int | None = None
    request_id: str | None = None


def _line_items(stage: Stage, units: Units) -> list[tuple[PriceUnit, Decimal]]:
    """(price unit, quantity) pairs the stage bills; every unit listed must have a price."""
    if stage is Stage.llm:
        # cached tokens are part of input_tokens: they are billed at the cached rate, the rest at the full
        # rate
        uncached = max(units.input_tokens - units.cached_tokens, 0)
        items = [(PriceUnit.token_in, Decimal(uncached)), (PriceUnit.token_out, Decimal(units.output_tokens))]
        if units.cached_tokens:
            items.append((PriceUnit.token_cached, Decimal(units.cached_tokens)))
        return items
    if stage is Stage.stt:
        return [(PriceUnit.stt_second, Decimal(units.audio_ms) / MS_PER_S)]
    if stage is Stage.tts:
        return [(PriceUnit.tts_char, Decimal(units.chars))]
    raise ValueError(f"stage {stage} is not billable")


def compute_cost(stage: Stage, units: Units, prices: Mapping[PriceUnit, Decimal]) -> Decimal | None:
    """Rupee cost of one call, or None when any billed unit has no price. None is kept apart from zero,
    so a gap in the price table stays visible.
    """
    items = _line_items(stage, units)
    if any(unit not in prices for unit, _ in items):
        return None
    return sum((qty * prices[unit] for unit, qty in items), Decimal(0))


async def record_usage(session: AsyncSession, settings: Settings, rec: UsageRecord) -> UsageEvent:
    """Price one call at today's rates on the current plan tier and add its usage row to the session.
    Flushes but does not commit; the caller owns the transaction.
    """
    items = _line_items(rec.stage, rec.units)
    # some models are billed under another product name
    price_model = PRICE_MODEL_ID.get(rec.model_id, rec.model_id)
    today = datetime.now(UTC).date()
    rows = await active_price_rows(session, price_model, today, settings.sarvam_plan_tier)
    cost = compute_cost(rec.stage, rec.units, {unit: row.inr_per_unit for unit, row in rows.items()})
    # ids of the price rows used, kept so the cost can be traced later
    pinned = [str(rows[unit].id) for unit, _ in items if unit in rows] if cost is not None else []
    event = UsageEvent(
        conversation_id=rec.conversation_id,
        run_id=rec.run_id,
        agent_id=rec.agent_id,
        stage=rec.stage,
        model_id=rec.model_id,
        input_tokens=rec.units.input_tokens,
        cached_tokens=rec.units.cached_tokens,
        output_tokens=rec.units.output_tokens,
        reasoning_tokens=rec.units.reasoning_tokens,
        audio_ms=rec.units.audio_ms,
        chars=rec.units.chars,
        latency_ms=rec.latency_ms,
        ttft_ms=rec.ttft_ms,
        price_ids=pinned,
        cost_inr=cost,
        estimated=rec.estimated,
        request_id=rec.request_id,
    )
    session.add(event)
    await session.flush()
    return event


def sum_cost(events: Sequence[UsageEvent]) -> Decimal | None:
    """Total rupees for some events, or None if any of them has no cost. A missing cost never counts as
    zero."""
    if any(event.cost_inr is None for event in events):
        return None
    return sum((event.cost_inr or Decimal(0) for event in events), Decimal(0))
