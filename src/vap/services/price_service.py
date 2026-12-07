from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from uuid import UUID

import structlog
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.retry import db_retry
from vap.models.enums import PriceUnit
from vap.models.price import Price
from vap.repositories import prices as repo
from vap.schemas.price import PriceCreate, PriceUpdate

log = structlog.get_logger()


class PriceNotFound(Exception):
    pass


class PriceKeyTaken(Exception):
    pass


class InvalidPriceWindow(Exception):
    pass


@db_retry
async def list_prices(
    session: AsyncSession, model_id: str | None, plan_tier: str | None, unit: PriceUnit | None
) -> Sequence[Price]:
    return await repo.list_prices(session, model_id, plan_tier, unit)


async def create_price(session: AsyncSession, data: PriceCreate) -> Price:
    price = Price(**data.model_dump())
    session.add(price)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise _classify(exc) from exc
    log.info("price.created", price_id=str(price.id))
    return price


@db_retry
async def update_price(session: AsyncSession, price_id: UUID, data: PriceUpdate) -> Price:
    price = await repo.get_price(session, price_id)
    if price is None:
        raise PriceNotFound
    changes = data.model_dump(exclude_unset=True)
    effective_to = changes.get("effective_to", price.effective_to)
    if effective_to is not None and effective_to < price.effective_from:
        raise InvalidPriceWindow
    for field, value in changes.items():
        setattr(price, field, value)
    session.add(price)
    await session.commit()
    log.info("price.updated", price_id=str(price_id))
    return price


async def active_price_rows(
    session: AsyncSession, model_id: str, on: date, plan_tier: str
) -> dict[PriceUnit, Price]:
    rows = await repo.active_rows(session, model_id, plan_tier, on)
    # rows are ordered by effective_from ascending, so the latest window overwrites earlier ones
    return {row.unit: row for row in rows}


async def active_prices(
    session: AsyncSession, model_id: str, on: date, plan_tier: str
) -> dict[PriceUnit, Decimal]:
    rows = await active_price_rows(session, model_id, on, plan_tier)
    return {unit: row.inr_per_unit for unit, row in rows.items()}


def _classify(exc: IntegrityError) -> Exception:
    if "effective_from" in str(exc.orig):
        return PriceKeyTaken()
    return exc  # unknown constraint: the global handler maps it by SQLSTATE
