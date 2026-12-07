"""The default price table, loaded by `vap seed-prices`. Rates are Sarvam's published prices, each row
naming its source. Every rate is stored per single unit, so the quoted per-million, per-minute and
per-1000-character figures are divided out here."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import get_args

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from vap.models.enums import PriceUnit
from vap.models.price import Price
from vap.repositories import prices as repo
from vap.schemas.price import PlanTier

log = structlog.get_logger()

# every seeded rate starts on this day
SEED_EFFECTIVE_FROM = date(2026, 12, 6)
# written on each row so the source of a rate is visible
SOURCE_NOTE = "docs.sarvam.ai pricing page 2026-12-06"
INTRODUCTORY_NOTE = f"{SOURCE_NOTE}; introductory through 2026-12-31"
# the introductory rate for the two 105b models ends here
INTRODUCTORY_END = date(2026, 12, 31)
# 8 decimal places, the precision of the price column
QUANTUM = Decimal("0.00000001")
TIERS: tuple[str, ...] = get_args(PlanTier)
# chat prices are quoted per million tokens
CHAT_DIVISOR = "1000000"
# speech is quoted per minute and stored per second
STT_DIVISOR = "60"
# text-to-speech is quoted per 1000 characters
TTS_DIVISOR = "1000"


@dataclass(frozen=True)
class SeedPrice:
    """One price row, ready to insert."""
    model_id: str
    unit: PriceUnit
    plan_tier: str
    inr_per_unit: Decimal
    effective_to: date | None = None
    source_note: str = SOURCE_NOTE
    effective_from: date = SEED_EFFECTIVE_FROM


def _row(
    model_id: str,
    unit: PriceUnit,
    plan_tier: str,
    rupees: str,
    divisor: str,
    effective_to: date | None = None,
    source_note: str = SOURCE_NOTE,
) -> SeedPrice:
    """Turn a quoted price into a per-unit rate, rounded to the stored precision."""
    per_unit = (Decimal(rupees) / Decimal(divisor)).quantize(QUANTUM)
    return SeedPrice(model_id, unit, plan_tier, per_unit, effective_to, source_note)


def _chat(
    model_id: str,
    token_in: str,
    token_cached: str,
    token_out: str,
    effective_to: date | None = None,
    source_note: str = SOURCE_NOTE,
) -> list[SeedPrice]:
    """Rows for one chat model: input, cached-input and output rates on every plan tier."""
    units = (
        (PriceUnit.token_in, token_in),
        (PriceUnit.token_cached, token_cached),
        (PriceUnit.token_out, token_out),
    )
    return [
        _row(model_id, unit, tier, rupees, CHAT_DIVISOR, effective_to, source_note)
        for tier in TIERS
        for unit, rupees in units
    ]


# quoted per minute of audio, by plan tier
STT_RUPEES_PER_MINUTE = {"pay_as_you_go": "0.49", "pro": "0.45", "growth": "0.41", "business": "0.38"}
TTS_V3_RUPEES_PER_1000_CHARS = {"pay_as_you_go": "3.00", "pro": "2.85", "growth": "2.70", "business": "2.60"}
TTS_V4_FLASH_RUPEES_PER_1000_CHARS = {"pay_as_you_go": "2.00", "pro": "1.85", "growth": "1.70"}

SEED_PRICES: list[SeedPrice] = [
    *_chat("sarvam-105b", "10", "0.25", "25", INTRODUCTORY_END, INTRODUCTORY_NOTE),
    *_chat("sarvam-105b-conversations", "10", "0.25", "25", INTRODUCTORY_END, INTRODUCTORY_NOTE),
    *_chat("glm5.3", "126", "20", "390"),
    *_chat("gemma4", "35", "10", "90"),
    *(
        _row("saaras", PriceUnit.stt_second, tier, rupees, STT_DIVISOR)
        for tier, rupees in STT_RUPEES_PER_MINUTE.items()
    ),
    *(
        _row("bulbul:v3", PriceUnit.tts_char, tier, rupees, TTS_DIVISOR)
        for tier, rupees in TTS_V3_RUPEES_PER_1000_CHARS.items()
    ),
    *(
        _row("bulbul:v4-flash", PriceUnit.tts_char, tier, rupees, TTS_DIVISOR)
        for tier, rupees in TTS_V4_FLASH_RUPEES_PER_1000_CHARS.items()
    ),
]


async def seed_prices(session: AsyncSession) -> int:
    """Insert every seed row whose key is not in the table yet. Safe to run again.
    Returns how many rows were added.
    """
    inserted = 0
    for row in SEED_PRICES:
        existing = await repo.get_by_key(session, row.model_id, row.unit, row.plan_tier, row.effective_from)
        if existing is not None:
            continue
        session.add(
            Price(
                model_id=row.model_id,
                unit=row.unit,
                plan_tier=row.plan_tier,
                inr_per_unit=row.inr_per_unit,
                effective_from=row.effective_from,
                effective_to=row.effective_to,
                source_note=row.source_note,
            )
        )
        inserted += 1
    await session.commit()
    log.info("prices.seeded", inserted=inserted)
    return inserted
