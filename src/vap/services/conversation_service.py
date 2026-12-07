"""Read side of conversation history: summaries and cost totals for the admin views and for a caller's
own history. Builds responses from stored rows and writes nothing."""

from collections import defaultdict
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.retry import db_retry
from vap.models.conversation import Conversation
from vap.models.ledger import UsageEvent
from vap.repositories import conversations as repo
from vap.runtime.events import TurnLatency
from vap.runtime.turn_store import usage_items
from vap.schemas.conversation import (
    ConversationDetail,
    ConversationSummary,
    HandoffRead,
    MessageRead,
    ToolCallRead,
    TurnRead,
)
from vap.services.ledger_service import sum_cost

# shown when an agent id no longer resolves to a name
UNKNOWN_AGENT = "(removed agent)"


class ConversationNotFound(Exception):
    """No conversation with that id, or it is not visible to the caller."""
    pass


async def _summaries(session: AsyncSession, convs: Sequence[Conversation]) -> list[ConversationSummary]:
    """Build summaries for many conversations with one query per table, not one per conversation."""
    if not convs:
        return []
    ids = [c.id for c in convs]
    apps = await repo.app_names(session, list({c.app_id for c in convs}))
    turns = await repo.turn_counts(session, ids)
    interrupted = await repo.interrupted_counts(session, ids)
    usage: dict[UUID, list[UsageEvent]] = defaultdict(list)
    for event in await repo.usage_for(session, ids):
        usage[event.conversation_id].append(event)
    out = []
    for c in convs:
        cost = sum_cost(usage[c.id])
        out.append(
            ConversationSummary(
                id=c.id, app_id=c.app_id, app_name=apps.get(c.app_id, ""), user_id=c.user_id,
                started_at=c.created_at, ended_at=c.ended_at, ended_reason=c.ended_reason,
                duration_ms=c.duration_ms, turns=turns.get(c.id, 0), handoff_count=c.handoff_count,
                interrupted_turns=interrupted.get(c.id, 0),
                cost_inr=cost, price_known=cost is not None,
            )  # fmt: skip
        )
    return out


@db_retry
async def list_conversations(
    session: AsyncSession, *, user_id: UUID | None, app_id: UUID | None, limit: int, offset: int
) -> list[ConversationSummary]:
    """List conversations, newest first. user_id and app_id are optional filters; None means no filter."""
    convs = await repo.list_conversations(session, user_id=user_id, app_id=app_id, limit=limit, offset=offset)
    return await _summaries(session, convs)


@db_retry
async def get_detail(
    session: AsyncSession, conversation_id: UUID, user_id: UUID | None
) -> ConversationDetail:
    """`user_id` scopes to one caller (404 for others' rows); None is the admin view."""
    conv = (
        await repo.get_any(session, conversation_id)
        if user_id is None
        else await repo.get_for_user(session, conversation_id, user_id)
    )
    if conv is None:
        raise ConversationNotFound
    bundle = await repo.turn_bundle(session, conv.id)
    summary = (await _summaries(session, [conv]))[0]
    agent_ids = {m.agent_id for m in bundle.messages if m.agent_id}
    agent_ids |= {h.from_agent_id for h in bundle.handoffs} | {h.to_agent_id for h in bundle.handoffs}
    names = await repo.agent_names(session, list(agent_ids))

    usage_by_run: dict[UUID, list[UsageEvent]] = defaultdict(list)
    for event in bundle.usage:
        usage_by_run[event.run_id].append(event)
    return ConversationDetail(
        summary=summary,
        messages=[
            MessageRead(
                id=m.id, run_id=m.run_id, role=m.role, agent_id=m.agent_id,
                agent_name=names.get(m.agent_id, UNKNOWN_AGENT) if m.agent_id else None,
                text=m.content, interrupted=m.interrupted, input_tokens=m.input_tokens,
                output_tokens=m.output_tokens, reasoning_tokens=m.reasoning_tokens, created_at=m.created_at,
            )  # fmt: skip
            for m in bundle.messages
        ],
        turns=[
            TurnRead(
                id=t.id, index=t.index, kind=t.kind, interrupted=t.interrupted,
                latency=TurnLatency(
                    eos_ms=t.eos_ms, stt_ms=t.stt_ms, llm_ttft_ms=t.llm_ttft_ms,
                    tts_ttfb_ms=t.tts_ttfb_ms, gap_ms=t.gap_ms, greet_ms=t.greet_ms,
                ),
                usage=usage_items(usage_by_run[t.id]), cost_inr=sum_cost(usage_by_run[t.id]),
            )  # fmt: skip
            for t in bundle.turns
        ],
        handoffs=[
            HandoffRead(
                run_id=h.run_id, from_agent=names.get(h.from_agent_id, UNKNOWN_AGENT),
                to_agent=names.get(h.to_agent_id, UNKNOWN_AGENT), issue_summary=h.issue_summary,
                announcement=h.announcement, confirmed=h.confirmed,
            )  # fmt: skip
            for h in bundle.handoffs
        ],
        tool_calls=[
            ToolCallRead(
                run_id=c.run_id, agent_id=c.agent_id, tool=c.tool, status=c.status,
                duration_ms=c.duration_ms, cached_hit=c.cached_hit,
            )  # fmt: skip
            for c in bundle.tool_calls
        ],
    )
