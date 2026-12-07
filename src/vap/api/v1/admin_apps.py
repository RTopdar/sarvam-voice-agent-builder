"""Admin endpoints for apps."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from vap.api.deps import SessionDep
from vap.schemas.app import AppCreate, AppRead, AppUpdate
from vap.services import app_service as service

router = APIRouter(prefix="/apps", tags=["admin-apps"])


@router.get("", response_model=list[AppRead])
async def list_apps(session: SessionDep, include_inactive: bool = False) -> list[AppRead]:
    """List apps. Inactive apps appear only when include_inactive is true. Each app shows its agent
    count and whether it is ready for calls.
    """
    return await service.list_apps(session, include_inactive)


@router.post("", response_model=AppRead, status_code=status.HTTP_201_CREATED)
async def create_app(data: AppCreate, session: SessionDep) -> AppRead:
    """Create an app. Answers 409 when the slug is already in use."""
    try:
        return await service.create_app(session, data)
    except service.AppSlugTaken as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "App slug already exists") from exc


@router.get("/{app_id}", response_model=AppRead)
async def get_app(app_id: UUID, session: SessionDep) -> AppRead:
    """Return one app with its readiness. Answers 404 if it does not exist."""
    try:
        return await service.get_app(session, app_id)
    except service.AppNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "App not found") from exc


@router.patch("/{app_id}", response_model=AppRead)
async def update_app(app_id: UUID, data: AppUpdate, session: SessionDep) -> AppRead:
    """Edit an app's name, general instruction, default language or history window."""
    try:
        return await service.update_app(session, app_id, data)
    except service.AppNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "App not found") from exc


@router.delete("/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_app(app_id: UUID, session: SessionDep) -> None:
    """Deactivate an app so that no new calls can start on it. Its data is kept."""
    try:
        await service.deactivate_app(session, app_id)
    except service.AppNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "App not found") from exc
