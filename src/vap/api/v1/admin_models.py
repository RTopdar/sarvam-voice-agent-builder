"""Admin endpoint that lists the Sarvam chat models which support tools, with prices and warnings."""

from fastapi import APIRouter, HTTPException, Request, status

from vap.api.deps import SessionDep, SettingsDep
from vap.schemas.models_catalog import ModelOption
from vap.services import model_catalog as service

router = APIRouter(prefix="/models", tags=["admin-models"])


@router.get("", response_model=list[ModelOption])
async def list_models(
    request: Request, session: SessionDep, settings: SettingsDep, refresh: bool = False
) -> list[ModelOption]:
    """List the chat models with prices and warnings. The list is cached for five minutes; pass refresh=true
    to fetch it again. Answers 502 when Sarvam's list is unavailable and nothing is cached.
    """
    try:
        return await service.list_options(session, request.app.state.model_catalog, settings, refresh)
    except service.CatalogUnavailable as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Sarvam model list unavailable") from exc
