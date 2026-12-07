"""Admin endpoints for reusable instruction and tone templates."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from vap.api.deps import SessionDep
from vap.schemas.template import TemplateCreate, TemplateRead, TemplateUpdate
from vap.services import template_service as service

router = APIRouter(prefix="/templates", tags=["admin-templates"])


@router.get("", response_model=list[TemplateRead])
async def list_templates(session: SessionDep) -> list[TemplateRead]:
    """List all templates, oldest first."""
    templates = await service.list_templates(session)
    return [TemplateRead.model_validate(t) for t in templates]


@router.post("", response_model=TemplateRead, status_code=status.HTTP_201_CREATED)
async def create_template(data: TemplateCreate, session: SessionDep) -> TemplateRead:
    """Create a template. Answers 409 when the name is taken."""
    try:
        template = await service.create_template(session, data)
    except service.TemplateNameTaken as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Template name already exists") from exc
    return TemplateRead.model_validate(template)


@router.get("/{template_id}", response_model=TemplateRead)
async def get_template(template_id: UUID, session: SessionDep) -> TemplateRead:
    """Return one template. Answers 404 if it does not exist."""
    try:
        template = await service.get_template(session, template_id)
    except service.TemplateNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Template not found") from exc
    return TemplateRead.model_validate(template)


@router.patch("/{template_id}", response_model=TemplateRead)
async def update_template(
    template_id: UUID, data: TemplateUpdate, session: SessionDep
) -> TemplateRead:
    """Edit a template. Answers 404 if it does not exist and 409 if the new name is taken."""
    try:
        template = await service.update_template(session, template_id, data)
    except service.TemplateNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Template not found") from exc
    except service.TemplateNameTaken as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Template name already exists") from exc
    return TemplateRead.model_validate(template)


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(template_id: UUID, session: SessionDep) -> None:
    """Delete a template. Agents that copied its text keep that text."""
    try:
        await service.delete_template(session, template_id)
    except service.TemplateNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Template not found") from exc
