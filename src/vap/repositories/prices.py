"""Queries on the price table. They fetch rows; the services decide what to do with them."""

from collections.abc import Sequence
from datetime import date
from uuid import UUID

from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from vap.models.enums import PriceUnit
from vap.models.price import Price


async def get_price(session: AsyncSession, price_id: UUID) -> Price | None:
    """Return the price row with this id, or None."""
    return await session.get(Price, price_id)


async def get_by_key(
    session: AsyncSession, model_id: str, unit: PriceUnit, plan_tier: str, effective_from: date
) -> Price | None:
    """Find the row with this exact key. The seed uses it to skip rows that already exist."""
    query = select(Price).where(
        Price.model_id == model_id,
        Price.unit == unit,
        Price.plan_tier == plan_tier,
        Price.effective_from == effective_from,
    )
    return (await session.execute(query)).scalar_one_or_none()


async def list_prices(
    session: AsyncSession, model_id: str | None, plan_tier: str | None, unit: PriceUnit | None
) -> Sequence[Price]:
    """All matching rows, ordered by model, unit, plan tier and start date."""
    query = select(Price).order_by(
        col(Price.model_id), col(Price.unit), col(Price.plan_tier), col(Price.effective_from)
    )
    if model_id is not None:
        query = query.where(col(Price.model_id) == model_id)
    if plan_tier is not None:
        query = query.where(col(Price.plan_tier) == plan_tier)
    if unit is not None:
        query = query.where(col(Price.unit) == unit)
    return (await session.execute(query)).scalars().all()


async def active_rows(session: AsyncSession, model_id: str, plan_tier: str, on: date) -> Sequence[Price]:
    """Rows whose window covers `on`, oldest start first. price_service lets the later rows win on overlap."""
    query = select(Price).where(
        col(Price.model_id) == model_id,
        col(Price.plan_tier) == plan_tier,
        col(Price.effective_from) <= on,
        or_(col(Price.effective_to).is_(None), col(Price.effective_to) >= on),
    )
    return (await session.execute(query.order_by(col(Price.effective_from)))).scalars().all()
