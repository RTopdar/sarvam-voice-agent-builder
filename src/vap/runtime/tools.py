import hashlib
import json
import time
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

import structlog
from langchain.agents.middleware import AgentMiddleware, ModelCallLimitMiddleware, ToolCallLimitMiddleware
from langchain_core.tools import BaseTool, StructuredTool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlmodel import col, func, select

from vap.core.config import Settings
from vap.models.ledger import ToolCall

log = structlog.get_logger()
CAP_MESSAGE = "Tool limit reached; answer without tools."
REPEAT_MESSAGE = "Repeated identical tool call refused; use the earlier result or answer the caller."
ERROR_MESSAGE = "The tool failed; answer without it."


@dataclass
class ToolCtx:
    conversation_id: UUID
    run_id: UUID
    agent_id: UUID
    session_factory: async_sessionmaker[AsyncSession]
    conversation_calls_used: int  # persisted ToolCall count at turn start; grows as the turn executes tools
    conversation_call_cap: int = 20


def _digest(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def _canonical(args: dict[str, Any]) -> str:
    return json.dumps(args, sort_keys=True, separators=(",", ":"), default=str)


async def _record(ctx: ToolCtx, call: ToolCall) -> None:
    async with ctx.session_factory() as session:
        session.add(call)
        await session.commit()


def guard_tool(tool: BaseTool, ctx: ToolCtx, *, side_effecting: bool, repeat_limit: int = 2) -> BaseTool:
    """Idempotent, loop-guarded, capped wrapper.

    Read-only results are cached per turn, side-effecting ones per conversation.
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
        async with ctx.session_factory() as session:
            hit = (await session.execute(by_key)).scalar_one_or_none()
            seen = (await session.execute(in_turn)).scalar_one()
        if seen >= repeat_limit:
            await _record(ctx, row("refused", REPEAT_MESSAGE, unique_key=extra_key()))
            return REPEAT_MESSAGE
        if hit is not None and hit.result is not None:
            output = str(hit.result.get("output", ""))
            await _record(ctx, row("ok", output, cached=True, unique_key=extra_key()))
            return output
        if ctx.conversation_calls_used >= ctx.conversation_call_cap:
            await _record(ctx, row("capped", CAP_MESSAGE, unique_key=extra_key()))
            return CAP_MESSAGE
        ctx.conversation_calls_used += 1
        try:
            output = str(await tool.ainvoke(args))
        except Exception as exc:  # noqa: BLE001  # a failing tool must not end the call
            log.warning("tool_failed", tool=tool.name, error=type(exc).__name__)
            await _record(ctx, row("error", ERROR_MESSAGE, unique_key=extra_key()))  # failures are not cached
            return ERROR_MESSAGE
        await _record(ctx, row("ok", output))
        return output

    return StructuredTool(
        name=tool.name, description=tool.description, args_schema=tool.get_input_schema(), coroutine=run
    )


def limit_middleware(
    settings: Settings, *, conversation_calls_used: int = 0
) -> list[AgentMiddleware[Any, Any, Any]]:
    left = max(settings.max_tool_calls_per_conversation - conversation_calls_used, 0)
    run_limit = min(settings.max_tool_calls_per_turn, left)
    return [
        ToolCallLimitMiddleware(run_limit=run_limit, exit_behavior="continue"),
        # "end" stops after the capped call with no answer; the turn runner speaks a canned apology (D-LLM-5)
        ModelCallLimitMiddleware(run_limit=settings.max_model_calls_per_turn, exit_behavior="end"),
    ]
