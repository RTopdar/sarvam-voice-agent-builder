from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from vap.core.retry import db_retry
from vap.models.agent import PromptTemplate


@db_retry
async def list_all(session: AsyncSession) -> Sequence[PromptTemplate]:
    query = select(PromptTemplate).order_by(col(PromptTemplate.created_at))
    return (await session.execute(query)).scalars().all()


@db_retry
async def get_by_id(session: AsyncSession, template_id: UUID) -> PromptTemplate | None:
    return await session.get(PromptTemplate, template_id)
