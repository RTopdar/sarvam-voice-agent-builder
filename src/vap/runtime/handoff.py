"""Agent transfers: which agents a caller can be handed to, the transfer tool, and its loop guards.

Hub and spoke: the orchestrator can transfer to any active department, and a department can only
transfer back to the orchestrator. The LLM asks for a transfer by calling `transfer_to`; the turn
runner (pipeline.py) performs it. Nothing here moves the caller by itself.
"""

from collections.abc import Sequence
from typing import TYPE_CHECKING, Literal

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field, create_model

from vap.models.agent import Agent

if TYPE_CHECKING:
    from vap.runtime.tools import ToolCtx

# the reserved key a department uses to hand the caller back to the orchestrator
ORCHESTRATOR_TARGET = "orchestrator"
HANDOFF_OK = "transferring"
HANDOFF_CAP_MESSAGE = "Handoff refused: too many transfers in this call. Help the caller yourself."
HANDOFF_REPEAT_MESSAGE = "Handoff refused: already transferred between these agents this turn."


def allowed_targets(agent: Agent, roster: Sequence[Agent]) -> dict[str, Agent]:
    """Hub and spoke: the orchestrator reaches active departments, a department only the orchestrator.

    `roster` must be the app's agents read at call time, so a newly added department is reachable at once.
    Only agents of the same app count, and the slug `orchestrator` is reserved for the hub key.
    """
    live = [a for a in roster if a.is_active and a.app_id == agent.app_id and a.id != agent.id]
    if agent.is_orchestrator:
        return {a.slug: a for a in live if not a.is_orchestrator and a.slug != ORCHESTRATOR_TARGET}
    hub = next((a for a in live if a.is_orchestrator), None)
    return {ORCHESTRATOR_TARGET: hub} if hub else {}


def handoff_allowed(
    state_handoff_count: int, cap: int, from_slug: str, to_slug: str, turn_pairs: set[tuple[str, str]]
) -> tuple[bool, str]:
    """Loop guard: bounded handoffs per conversation and no repeated pair within one turn."""
    if state_handoff_count >= cap:
        return False, HANDOFF_CAP_MESSAGE
    if (from_slug, to_slug) in turn_pairs:
        return False, HANDOFF_REPEAT_MESSAGE
    return True, ""


def make_transfer_tool(targets: Sequence[str], ctx: "ToolCtx | None" = None) -> BaseTool:
    """Build the `transfer_to` tool whose `target` accepts only `targets`.

    With `ctx`, refuses per `handoff_allowed`; the runner treats any result but HANDOFF_OK as refused.
    """
    # an off-enum target fails schema validation: the loop continues with an error ToolMessage (D-LLM-4)
    args: type[BaseModel] = create_model(
        "TransferArgs",
        target=(Literal[tuple(targets)], Field(description="Slug of the agent to take the caller")),  # type: ignore[valid-type]
        issue_summary=(str, Field(min_length=1, max_length=600, description="What the caller needs")),
        announcement=(str, Field(min_length=1, max_length=300, description="One short line for the caller")),
    )

    def transfer_to(target: str, issue_summary: str, announcement: str) -> str:  # noqa: ARG001
        if ctx is None:
            return HANDOFF_OK
        pairs = ctx.turn_pairs
        ok, reason = handoff_allowed(ctx.handoff_count, ctx.handoff_cap, ctx.from_slug, target, pairs)
        if ok:
            ctx.turn_pairs.add((ctx.from_slug, target))
        return HANDOFF_OK if ok else reason

    return StructuredTool.from_function(
        transfer_to,
        name="transfer_to",
        description="Hand the caller to another agent. Call this alone, with no other tool in the same step.",
        args_schema=args,
        return_direct=True,
    )


def tools_for_turn(
    agent: Agent,
    roster: Sequence[Agent],
    *,
    handoff_allowed: bool,
    extra: Sequence[BaseTool],
    ctx: "ToolCtx | None" = None,
) -> list[BaseTool]:
    """Tools for one LLM pass: the transfer tool (if allowed and a target exists) plus `extra`."""
    targets = allowed_targets(agent, roster)
    handoff = [make_transfer_tool(list(targets), ctx)] if handoff_allowed and targets else []
    return [*handoff, *extra]
