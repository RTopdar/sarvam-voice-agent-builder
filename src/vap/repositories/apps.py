from collections.abc import Iterable, Sequence
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from vap.core.retry import db_retry
from vap.models.agent import Agent
from vap.models.app import App


async def get_app(session: AsyncSession, app_id: UUID) -> App | None:
    return await session.get(App, app_id)


@db_retry
async def get_by_slug(session: AsyncSession, slug: str) -> App | None:
    query = select(App).where(App.slug == slug)
    return (await session.execute(query)).scalar_one_or_none()


@db_retry
async def list_apps(session: AsyncSession, include_inactive: bool) -> list[App]:
    query = select(App).order_by(col(App.created_at))
    if not include_inactive:
        query = query.where(col(App.is_active).is_(True))
    return list((await session.execute(query)).scalars().all())


@db_retry
async def count_active_agents(session: AsyncSession, app_ids: Iterable[UUID]) -> dict[UUID, int]:
    query = (
        select(Agent.app_id, func.count())
        .where(col(Agent.app_id).in_(list(app_ids)), col(Agent.is_active).is_(True))
        .group_by(col(Agent.app_id))
    )
    rows: Sequence[tuple[UUID, int]] = (await session.execute(query)).all()
    return dict(rows)


@db_retry
async def orchestrator_owners(session: AsyncSession, agent_ids: Iterable[UUID]) -> dict[UUID, UUID]:
    query = select(Agent.id, Agent.app_id).where(
        col(Agent.id).in_(list(agent_ids)),
        col(Agent.is_active).is_(True),
        col(Agent.is_orchestrator).is_(True),
    )
    rows = (await session.execute(query)).all()
    return dict(rows)
