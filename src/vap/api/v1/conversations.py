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
    return await service.list_conversations(
        session, user_id=user.id, app_id=None, limit=limit, offset=offset
    )


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_mine(conversation_id: UUID, user: CurrentUser, session: SessionDep) -> ConversationDetail:
    try:
        return await service.get_detail(session, conversation_id, user.id)
    except service.ConversationNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found") from exc
