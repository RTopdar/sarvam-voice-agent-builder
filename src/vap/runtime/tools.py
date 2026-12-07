"""Tool wrapper for the voice agent: idempotent results, repeat and call caps, and a ledger row per call.

Side-effecting tools are deduplicated per conversation, read-only ones per turn. The messages below
are what the model reads back in place of a result, so the agent can carry on without the tool.
"""

import asyncio
import hashlib
import json
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import structlog
from langchain.agents.middleware import AgentMiddleware, ModelCallLimitMiddleware, ToolCallLimitMiddleware
from langchain_core.tools import BaseTool, StructuredTool
from sqlalchemy import delete as sql_delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlmodel import col, func, select, update

from vap.core.config import Settings
from vap.models.ledger import ToolCall

log = structlog.get_logger()
CAP_MESSAGE = "Tool limit reached; answer without tools."
REPEAT_MESSAGE = "Repeated identical tool call refused; use the earlier result or answer the caller."
IN_PROGRESS_MESSAGE = "The same request is already being handled; do not repeat it."
PENDING_TTL_S = 120  # a pending row older than this belongs to a dead call and is reclaimed
ERROR_MESSAGE = "The tool failed; answer without it."


@dataclass
class ToolCtx:
    """Per-pass context shared by the tools of one agent pass; the counters are updated as calls run."""

    conversation_id: UUID
    run_id: UUID
    agent_id: UUID
    session_factory: async_sessionmaker[AsyncSession]
    conversation_calls_used: int  # persisted ToolCall count at turn start; grows as the turn executes tools
    conversation_call_cap: int = 20
    # consulted by transfer_to; the runner passes the live counters
    handoff_count: int = 0
    handoff_cap: int = 6
    from_slug: str = ""
    turn_pairs: set[tuple[str, str]] = field(default_factory=set)


def _digest(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def _canonical(args: dict[str, Any]) -> str:
    return json.dumps(args, sort_keys=True, separators=(",", ":"), default=str)


async def _record(ctx: ToolCtx, call: ToolCall) -> None:
    """Best effort: a ledger failure must never reach the agent loop."""
    try:
        async with ctx.session_factory() as session:
            session.add(call)
            await session.commit()
    except Exception as exc:  # noqa: BLE001
        log.warning("tool_call_record_failed", tool=call.tool, error=type(exc).__name__)


async def _claim(ctx: ToolCtx, call: ToolCall) -> bool | None:
    """Insert the pending row first. True: claimed. False: another call owns the key. None: DB failure."""
    try:
        async with ctx.session_factory() as session:
            session.add(call)
            await session.commit()
    except IntegrityError:
        return False
    except Exception as exc:  # noqa: BLE001
        log.warning("tool_call_claim_failed", tool=call.tool, error=type(exc).__name__)
        return None
    return True


def _is_stale(call: ToolCall) -> bool:
    created = call.created_at if call.created_at.tzinfo else call.created_at.replace(tzinfo=UTC)
    return (datetime.now(UTC) - created).total_seconds() > PENDING_TTL_S


async def _settle(ctx: ToolCtx, key: str, output: str | None, duration_ms: int) -> None:
    """Complete the pending row, or drop it (output None) so a failure is not cached."""
    try:
        async with ctx.session_factory() as session:
            where = (
                col(ToolCall.conversation_id) == ctx.conversation_id,
                col(ToolCall.idempotency_key) == key,
            )
            if output is None:
                await session.execute(sql_delete(ToolCall).where(*where))
            else:
                values = {"status": "ok", "result": {"output": output}, "duration_ms": duration_ms}
                await session.execute(update(ToolCall).where(*where).values(**values))
            await session.commit()
    except Exception as exc:  # noqa: BLE001
        log.warning("tool_call_settle_failed", error=type(exc).__name__)


async def _lookup(ctx: ToolCtx, by_key: Any, in_turn: Any) -> tuple[ToolCall | None, int]:
    try:
        async with ctx.session_factory() as session:
            hit = (await session.execute(by_key)).scalar_one_or_none()
            return hit, (await session.execute(in_turn)).scalar_one()
    except Exception as exc:  # noqa: BLE001
        log.warning("tool_call_lookup_failed", error=type(exc).__name__)
        return None, 0


def _stored(call: ToolCall | None) -> str | None:
    if call is None or call.status != "ok" or call.result is None:
        return None
    return str(call.result.get("output", ""))


def guard_tool(tool: BaseTool, ctx: ToolCtx, *, side_effecting: bool, repeat_limit: int = 2) -> BaseTool:
    """Idempotent, loop-guarded, capped wrapper.

    Read-only results are cached per turn, side-effecting ones per conversation. A side-effecting call
    claims its key with a pending row before running, so concurrent identical calls run the tool once.
    """

    async def run(**args: Any) -> str:
        started = time.monotonic()
        canonical = _canonical(args)
        args_hash = _digest(tool.name, canonical)
        key = _digest(
            str(ctx.conversation_id), "conv" if side_effecting else str(ctx.run_id),
            tool.name, canonical, str(args.get("request_id")),
        )  # fmt: skip

        def row(status: str, result: str, *, cached: bool = False, unique_key: str | None = None) -> ToolCall:
            return ToolCall(
                conversation_id=ctx.conversation_id, run_id=ctx.run_id, agent_id=ctx.agent_id,
                tool=tool.name, args_hash=args_hash, idempotency_key=unique_key or key, status=status,
                result={"output": result}, cached_hit=cached,
                duration_ms=int((time.monotonic() - started) * 1000),
            )  # fmt: skip

        def extra_key() -> str:
            return f"{key}#{uuid4().hex}"  # repeat rows must not collide with the unique key

        by_key = select(ToolCall).where(
            col(ToolCall.conversation_id) == ctx.conversation_id, col(ToolCall.idempotency_key) == key
        )
        in_turn = (
            select(func.count())
            .select_from(ToolCall)
            .where(col(ToolCall.run_id) == ctx.run_id, col(ToolCall.args_hash) == args_hash)
        )
        hit, seen = await _lookup(ctx, by_key, in_turn)
        # the same call again and again in one turn is a loop: refuse it so the model moves on
        if seen >= repeat_limit:
            await _record(ctx, row("refused", REPEAT_MESSAGE, unique_key=extra_key()))
            return REPEAT_MESSAGE
        if (output := _stored(hit)) is not None:
            await _record(ctx, row("ok", output, cached=True, unique_key=extra_key()))
            return output
        if hit is not None and _is_stale(hit):
            await _settle(ctx, key, None, 0)
            hit = None
        if hit is not None:  # pending: another call holds the key
            return IN_PROGRESS_MESSAGE
        if ctx.conversation_calls_used >= ctx.conversation_call_cap:
            await _record(ctx, row("capped", CAP_MESSAGE, unique_key=extra_key()))
            return CAP_MESSAGE
        if side_effecting:
            # claim the key before running, so a duplicate that races us cannot run the tool twice
            claimed = await _claim(ctx, row("pending", ""))
            if claimed is None:
                return ERROR_MESSAGE
            if not claimed:
                owner, _ = await _lookup(ctx, by_key, in_turn)
                return _stored(owner) or IN_PROGRESS_MESSAGE
        ctx.conversation_calls_used += 1
        try:
            output = str(await tool.ainvoke(args))
        except Exception as exc:  # noqa: BLE001  # a failing tool must not end the call
            log.warning("tool_failed", tool=tool.name, error=type(exc).__name__)
            if side_effecting:
                await _settle(ctx, key, None, 0)
            await _record(ctx, row("error", ERROR_MESSAGE, unique_key=extra_key()))  # failures are not cached
            return ERROR_MESSAGE
        except BaseException:  # barge-in cancels the task: free the key, then let the cancel propagate
            if side_effecting:
                await asyncio.shield(_settle(ctx, key, None, 0))
            raise
        if side_effecting:
            await _settle(ctx, key, output, int((time.monotonic() - started) * 1000))
        else:
            await _record(ctx, row("ok", output))
        return output

    return StructuredTool(
        name=tool.name, description=tool.description, args_schema=tool.get_input_schema(), coroutine=run
    )


def limit_middleware(
    settings: Settings, *, conversation_calls_used: int = 0
) -> list[AgentMiddleware[Any, Any, Any]]:
    """Per-turn caps for the agent loop: tool calls (the rest of the conversation budget) and model calls."""
    left = max(settings.max_tool_calls_per_conversation - conversation_calls_used, 0)
    run_limit = min(settings.max_tool_calls_per_turn, left)
    return [
        ToolCallLimitMiddleware(run_limit=run_limit, exit_behavior="continue"),
        # "end" stops after the capped call with no answer; the turn runner speaks a canned apology (D-LLM-5)
        ModelCallLimitMiddleware(run_limit=settings.max_model_calls_per_turn, exit_behavior="end"),
    ]
