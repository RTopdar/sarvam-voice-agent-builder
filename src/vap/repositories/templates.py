"""Queries on prompt templates."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from vap.models.agent import PromptTemplate


async def list_all(session: AsyncSession) -> Sequence[PromptTemplate]:
    """All templates, oldest first."""
    query = select(PromptTemplate).order_by(col(PromptTemplate.created_at))
    return (await session.execute(query)).scalars().all()


async def get_by_id(session: AsyncSession, template_id: UUID) -> PromptTemplate | None:
    """Return the template with this id, or None if it does not exist."""
    return await session.get(PromptTemplate, template_id)
