"""Start a voice call: create the user-scoped conversation for an app's orchestrator."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from vap.models import Conversation, User
from vap.models.enums import Channel
from vap.repositories.apps import get_app, orchestrator_owners
from vap.runtime.pipeline import CallState
from vap.services.runtime_prompt import CallerContext


class AppNotReady(Exception):
    """Unknown or inactive app, or no active orchestrator."""


async def start_call(session: AsyncSession, user: User, app_id: UUID) -> CallState:
    app = await get_app(session, app_id)
    if app is None or not app.is_active or app.orchestrator_agent_id is None:
        raise AppNotReady
    orch_id = app.orchestrator_agent_id
    if (await orchestrator_owners(session, [orch_id])).get(orch_id) != app.id:
        raise AppNotReady
    conv = Conversation(
        user_id=user.id, app_id=app.id, entry_agent_id=orch_id, active_agent_id=orch_id,
        caller_ref=str(user.id), channel=Channel.voice,
    )  # fmt: skip
    session.add(conv)
    await session.commit()
    caller = CallerContext(user.id, user.full_name, user.preferred_language or app.default_language)
    return CallState(conv.id, user.id, app, orch_id, caller, 0)
