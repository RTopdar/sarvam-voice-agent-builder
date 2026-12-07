"""Read-only queries about conversations and the rows that belong to them: turns, messages, handoffs,
tool calls and usage."""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from vap.models.agent import Agent
from vap.models.app import App
from vap.models.conversation import AgentRun, Conversation, Message
from vap.models.enums import TurnKind
from vap.models.ledger import HandoffEvent, ToolCall, UsageEvent


@dataclass
class TurnBundle:
    """Everything stored for one conversation, loaded together."""
    messages: list[Message]
    turns: list[AgentRun]
    usage: list[UsageEvent]
    handoffs: list[HandoffEvent]
    tool_calls: list[ToolCall]


async def get_for_user(session: AsyncSession, conversation_id: UUID, user_id: UUID) -> Conversation | None:
    """The conversation, but only if user_id owns it. Otherwise None, which the API reports as not found."""
    query = select(Conversation).where(
        col(Conversation.id) == conversation_id, col(Conversation.user_id) == user_id
    )
    return (await session.execute(query)).scalar_one_or_none()


async def get_any(session: AsyncSession, conversation_id: UUID) -> Conversation | None:
    """Admin only: no user scoping."""
    return await session.get(Conversation, conversation_id)


async def list_conversations(
    session: AsyncSession, *, user_id: UUID | None, app_id: UUID | None, limit: int, offset: int
) -> Sequence[Conversation]:
    """Newest first. user_id and app_id narrow the list when they are given."""
    query = select(Conversation).order_by(col(Conversation.created_at).desc(), col(Conversation.id).desc())
    if user_id is not None:
        query = query.where(col(Conversation.user_id) == user_id)
    if app_id is not None:
        query = query.where(col(Conversation.app_id) == app_id)
    return (await session.execute(query.limit(limit).offset(offset))).scalars().all()


async def recent_messages(session: AsyncSession, conversation_id: UUID, limit: int) -> list[Message]:
    """The last `limit` messages, in time order."""
    query = (
        select(Message)
        .where(col(Message.conversation_id) == conversation_id)
        .order_by(col(Message.created_at).desc(), col(Message.id).desc())
        .limit(limit)
    )
    return list(reversed((await session.execute(query)).scalars().all()))


async def next_turn_index(session: AsyncSession, conversation_id: UUID) -> int:
    """Index for the next turn: one more than the highest so far, or 0 for the first turn."""
    query = select(func.max(col(AgentRun.index))).where(col(AgentRun.conversation_id) == conversation_id)
    latest = (await session.execute(query)).scalar_one()
    return 0 if latest is None else latest + 1


async def caller_turns_before(session: AsyncSession, conversation_id: UUID, index: int) -> int:
    """How many caller turns come before this index. Zero means this is the caller's first turn."""
    query = select(func.count()).select_from(AgentRun).where(
        col(AgentRun.conversation_id) == conversation_id,
        col(AgentRun.kind) == TurnKind.caller,
        col(AgentRun.index) < index,
    )
    return (await session.execute(query)).scalar_one()


async def turn_bundle(session: AsyncSession, conversation_id: UUID) -> TurnBundle:
    """Load a conversation's messages, turns, usage, handoffs and tool calls, one query each."""
    async def rows[T](model: type[T], order: object) -> list[T]:
        query = select(model).where(col(model.conversation_id) == conversation_id).order_by(order)  # type: ignore[attr-defined]
        return list((await session.execute(query)).scalars().all())

    return TurnBundle(
        messages=await rows(Message, col(Message.created_at)),
        turns=await rows(AgentRun, col(AgentRun.index)),
        usage=await rows(UsageEvent, col(UsageEvent.created_at)),
        handoffs=await rows(HandoffEvent, col(HandoffEvent.created_at)),
        tool_calls=await rows(ToolCall, col(ToolCall.created_at)),
    )


async def count_tool_calls(session: AsyncSession, conversation_id: UUID) -> int:
    """Number of tool calls recorded for the conversation."""
    query = select(func.count()).select_from(ToolCall).where(col(ToolCall.conversation_id) == conversation_id)
    return (await session.execute(query)).scalar_one()


async def turn_counts(session: AsyncSession, conversation_ids: Sequence[UUID]) -> dict[UUID, int]:
    """Turns per conversation for a batch of ids. Conversations with no turns are absent from the result."""
    query = (
        select(AgentRun.conversation_id, func.count())
        .where(col(AgentRun.conversation_id).in_(conversation_ids))
        .group_by(col(AgentRun.conversation_id))
    )
    return {cid: n for cid, n in (await session.execute(query)).all()}


async def interrupted_counts(session: AsyncSession, conversation_ids: Sequence[UUID]) -> dict[UUID, int]:
    """Interrupted turns per conversation for a batch of ids."""
    query = (
        select(AgentRun.conversation_id, func.count())
        .where(col(AgentRun.conversation_id).in_(conversation_ids), col(AgentRun.interrupted).is_(True))
        .group_by(col(AgentRun.conversation_id))
    )
    return {cid: n for cid, n in (await session.execute(query)).all()}


async def usage_for(session: AsyncSession, conversation_ids: Sequence[UUID]) -> list[UsageEvent]:
    """Every usage row for a batch of conversations."""
    query = select(UsageEvent).where(col(UsageEvent.conversation_id).in_(conversation_ids))
    return list((await session.execute(query)).scalars().all())


async def app_names(session: AsyncSession, app_ids: Sequence[UUID]) -> dict[UUID, str]:
    """Name per app id. Unknown ids are absent from the result."""
    query = select(App.id, App.name).where(col(App.id).in_(app_ids))
    return {i: name for i, name in (await session.execute(query)).all()}


async def agent_names(session: AsyncSession, agent_ids: Sequence[UUID]) -> dict[UUID, str]:
    """Name per agent id. Unknown ids are absent from the result."""
    query = select(Agent.id, Agent.name).where(col(Agent.id).in_(agent_ids))
    return {i: name for i, name in (await session.execute(query)).all()}
