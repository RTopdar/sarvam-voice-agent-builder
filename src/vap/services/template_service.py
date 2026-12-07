from uuid import UUID

import structlog
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.retry import db_retry
from vap.models.agent import PromptTemplate
from vap.repositories import templates as repo
from vap.schemas.template import TemplateCreate, TemplateUpdate

log = structlog.get_logger()


class TemplateNotFound(Exception):
    pass


class TemplateNameTaken(Exception):
    pass


@db_retry
async def list_templates(session: AsyncSession) -> list[PromptTemplate]:
    return list(await repo.list_all(session))


async def load_template(session: AsyncSession, template_id: UUID) -> PromptTemplate:
    template = await repo.get_by_id(session, template_id)
    if template is None:
        raise TemplateNotFound
    return template


get_template = db_retry(load_template)  # for callers that own the transaction


async def create_template(session: AsyncSession, data: TemplateCreate) -> PromptTemplate:
    template = PromptTemplate(**data.model_dump())
    session.add(template)
    await _commit(session)
    log.info("template.created", template_id=str(template.id))
    return template


@db_retry
async def update_template(
    session: AsyncSession, template_id: UUID, data: TemplateUpdate
) -> PromptTemplate:
    template = await load_template(session, template_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(template, field, value)
    session.add(template)
    await _commit(session)
    log.info("template.updated", template_id=str(template.id))
    return template


async def delete_template(session: AsyncSession, template_id: UUID) -> None:
    template = await load_template(session, template_id)
    await session.delete(template)
    await session.commit()
    log.info("template.deleted", template_id=str(template_id))


async def _commit(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise TemplateNameTaken from exc
