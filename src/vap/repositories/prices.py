from collections.abc import Sequence
from datetime import date
from uuid import UUID

from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from vap.core.retry import db_retry
from vap.models.enums import PriceUnit
from vap.models.price import Price


@db_retry
async def get_price(session: AsyncSession, price_id: UUID) -> Price | None:
    return await session.get(Price, price_id)


@db_retry
async def get_by_key(
    session: AsyncSession, model_id: str, unit: PriceUnit, plan_tier: str, effective_from: date
) -> Price | None:
    query = select(Price).where(
        Price.model_id == model_id,
        Price.unit == unit,
        Price.plan_tier == plan_tier,
        Price.effective_from == effective_from,
    )
    return (await session.execute(query)).scalar_one_or_none()


@db_retry
async def list_prices(
    session: AsyncSession, model_id: str | None, plan_tier: str | None, unit: PriceUnit | None
) -> Sequence[Price]:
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


@db_retry
async def active_rows(session: AsyncSession, model_id: str, plan_tier: str, on: date) -> Sequence[Price]:
    query = select(Price).where(
        col(Price.model_id) == model_id,
        col(Price.plan_tier) == plan_tier,
        col(Price.effective_from) <= on,
        or_(col(Price.effective_to).is_(None), col(Price.effective_to) >= on),
    )
    return (await session.execute(query.order_by(col(Price.effective_from)))).scalars().all()
