from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from vap.models.agent import Agent


async def get_agent(session: AsyncSession, agent_id: UUID) -> Agent | None:
    return await session.get(Agent, agent_id)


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
