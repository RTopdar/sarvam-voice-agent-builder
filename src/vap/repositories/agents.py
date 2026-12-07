from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from vap.core.retry import db_retry
from vap.models.agent import Agent
from vap.models.app import App


async def get_agent(session: AsyncSession, agent_id: UUID) -> Agent | None:
    return await session.get(Agent, agent_id)


@db_retry
async def list_agents(session: AsyncSession, app_id: UUID, include_inactive: bool) -> list[Agent]:
    query = select(Agent).where(Agent.app_id == app_id).order_by(col(Agent.created_at))
    if not include_inactive:
        query = query.where(col(Agent.is_active).is_(True))
    return list((await session.execute(query)).scalars().all())


async def active_orchestrator(session: AsyncSession, app_id: UUID) -> Agent | None:
    query = select(Agent).where(
        Agent.app_id == app_id,
        col(Agent.is_orchestrator).is_(True),
        col(Agent.is_active).is_(True),
    )
    return (await session.execute(query)).scalars().first()


async def lock_app(session: AsyncSession, app_id: UUID) -> App | None:
    query = select(App).where(App.id == app_id).with_for_update()
    return (await session.execute(query)).scalar_one_or_none()


async def slug_exists(session: AsyncSession, app_id: UUID, slug: str) -> bool:
    query = select(col(Agent.id)).where(Agent.app_id == app_id, Agent.slug == slug)
    return (await session.execute(query)).first() is not None
