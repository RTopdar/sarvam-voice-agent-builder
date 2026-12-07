"""Queries on apps. Also counts active agents per app and finds the live orchestrators."""

from collections.abc import Iterable, Sequence
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from vap.models.agent import Agent
from vap.models.app import App


async def get_app(session: AsyncSession, app_id: UUID) -> App | None:
    return await session.get(App, app_id)


async def get_by_slug(session: AsyncSession, slug: str) -> App | None:
    """Find an app by its slug. The demo seed uses this to check whether it already exists."""
    query = select(App).where(App.slug == slug)
    return (await session.execute(query)).scalar_one_or_none()


async def list_apps(session: AsyncSession, include_inactive: bool) -> list[App]:
    """Apps, oldest first. Inactive apps are hidden unless include_inactive is true."""
    query = select(App).order_by(col(App.created_at))
    if not include_inactive:
        query = query.where(col(App.is_active).is_(True))
    return list((await session.execute(query)).scalars().all())


async def count_active_agents(session: AsyncSession, app_ids: Iterable[UUID]) -> dict[UUID, int]:
    """Active agent count per app for the given ids. Apps with no active agents are absent from the result."""
    query = (
        select(Agent.app_id, func.count())
        .where(col(Agent.app_id).in_(list(app_ids)), col(Agent.is_active).is_(True))
        .group_by(col(Agent.app_id))
    )
    rows: Sequence[tuple[UUID, int]] = (await session.execute(query)).all()
    return dict(rows)


async def orchestrator_owners(session: AsyncSession, agent_ids: Iterable[UUID]) -> dict[UUID, UUID]:
    """For each id that is an active orchestrator, the app it belongs to. Used to check that an app can
    take calls."""
    query = select(Agent.id, Agent.app_id).where(
        col(Agent.id).in_(list(agent_ids)),
        col(Agent.is_active).is_(True),
        col(Agent.is_orchestrator).is_(True),
    )
    rows = (await session.execute(query)).all()
    return dict(rows)
