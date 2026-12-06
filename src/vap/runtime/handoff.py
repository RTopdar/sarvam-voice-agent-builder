from collections.abc import Sequence
from typing import Literal

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field, create_model

from vap.models.agent import Agent

ORCHESTRATOR_TARGET = "orchestrator"


def allowed_targets(agent: Agent, roster: Sequence[Agent]) -> dict[str, Agent]:
    """Hub and spoke: the orchestrator reaches active departments, a department only the orchestrator.

    `roster` must be the app's agents read at call time, so a newly added department is reachable at once.
    """
    active = [a for a in roster if a.is_active]
    if agent.is_orchestrator:
        return {a.slug: a for a in active if not a.is_orchestrator}
    hub = next((a for a in active if a.is_orchestrator), None)
    return {ORCHESTRATOR_TARGET: hub} if hub else {}


def make_transfer_tool(targets: Sequence[str]) -> BaseTool:
    # an off-enum target fails schema validation: the loop continues with an error ToolMessage (D-LLM-4)
    args: type[BaseModel] = create_model(
        "TransferArgs",
        target=(Literal[tuple(targets)], Field(description="Slug of the agent to take the caller")),  # type: ignore[valid-type]
        issue_summary=(str, Field(min_length=1, max_length=600, description="What the caller needs")),
        announcement=(str, Field(min_length=1, max_length=300, description="One short line for the caller")),
    )

    def transfer_to(target: str, issue_summary: str, announcement: str) -> str:  # noqa: ARG001
        return "transferring"

    return StructuredTool.from_function(
        transfer_to,
        name="transfer_to",
        description="Hand the caller to another agent. Call this alone, with no other tool in the same step.",
        args_schema=args,
        return_direct=True,
    )


def tools_for_turn(
    agent: Agent, roster: Sequence[Agent], *, handoff_allowed: bool, extra: Sequence[BaseTool]
) -> list[BaseTool]:
    targets = allowed_targets(agent, roster)
    handoff = [make_transfer_tool(list(targets))] if handoff_allowed and targets else []
    return [*handoff, *extra]
