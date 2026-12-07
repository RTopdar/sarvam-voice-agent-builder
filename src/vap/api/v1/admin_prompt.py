"""Admin endpoint that previews how many tokens each part of an app's prompt uses."""

from fastapi import APIRouter, HTTPException, status

from vap.api.deps import SessionDep
from vap.schemas.prompt import PromptPreview, PromptPreviewRequest
from vap.services import app_service, prompt_service

router = APIRouter(tags=["admin-prompt"])


@router.post("/prompt-preview", response_model=PromptPreview)
async def prompt_preview(data: PromptPreviewRequest, session: SessionDep) -> PromptPreview:
    """Count the tokens of each prompt part for an app, using a draft instruction and tone. Saves nothing.
    Answers 503 when the tokenizer cannot load in time.
    """
    try:
        return await prompt_service.build_preview(session, data.app_id, data.instructions, data.tone)
    except app_service.AppNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "App not found") from exc
    except prompt_service.TokenizerUnavailable as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Tokenizer unavailable") from exc
