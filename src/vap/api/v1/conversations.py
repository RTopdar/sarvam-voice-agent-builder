"""Endpoints for the signed-in user's own conversation history."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from vap.api.deps import CurrentUser, SessionDep
from vap.schemas.conversation import ConversationDetail, ConversationSummary
from vap.services import conversation_service as service

router = APIRouter(prefix="/conversations", tags=["conversations"])

Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0)]


@router.get("", response_model=list[ConversationSummary])
async def list_mine(
    user: CurrentUser, session: SessionDep, limit: Limit = 50, offset: Offset = 0
) -> list[ConversationSummary]:
    """List your conversations, newest first. limit is 1 to 200 (default 50)."""
    return await service.list_conversations(
        session, user_id=user.id, app_id=None, limit=limit, offset=offset
    )


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_mine(conversation_id: UUID, user: CurrentUser, session: SessionDep) -> ConversationDetail:
    """Full history of one of your conversations. Answers 404 for conversations that are not yours."""
    try:
        return await service.get_detail(session, conversation_id, user.id)
    except service.ConversationNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found") from exc
