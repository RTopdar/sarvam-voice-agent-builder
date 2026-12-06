from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from vap.models.agent import Agent, PromptTemplate


async def list_all(session: AsyncSession) -> Sequence[PromptTemplate]:
    query = select(PromptTemplate).order_by(col(PromptTemplate.created_at))
    return (await session.execute(query)).scalars().all()


async def get_by_id(session: AsyncSession, template_id: UUID) -> PromptTemplate | None:
    return await session.get(PromptTemplate, template_id)


async def unlink_agents(session: AsyncSession, template_id: UUID) -> None:
    # agents keep their copied text; only the provenance pointer is dropped
    await session.execute(
        update(Agent)  # type: ignore[arg-type]
        .where(Agent.source_template_id == template_id)  # type: ignore[arg-type]
        .values(source_template_id=None)
    )
