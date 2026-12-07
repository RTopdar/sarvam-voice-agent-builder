"""Admin endpoints for the conversations of every user."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from vap.api.deps import SessionDep
from vap.api.v1.conversations import Limit, Offset
from vap.schemas.conversation import ConversationDetail, ConversationSummary
from vap.services import conversation_service as service

router = APIRouter(prefix="/conversations", tags=["admin-conversations"])


@router.get("", response_model=list[ConversationSummary])
async def list_all(
    session: SessionDep,
    app_id: UUID | None = None,
    user_id: UUID | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> list[ConversationSummary]:
    """List conversations across all users, newest first. Filter by app or by user."""
    return await service.list_conversations(
        session, user_id=user_id, app_id=app_id, limit=limit, offset=offset
    )


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_any(conversation_id: UUID, session: SessionDep) -> ConversationDetail:
    """Full history of any conversation. Answers 404 if it does not exist."""
    try:
        return await service.get_detail(session, conversation_id, None)
    except service.ConversationNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found") from exc
