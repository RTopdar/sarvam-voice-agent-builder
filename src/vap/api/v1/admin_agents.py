"""Admin endpoints for agents: list, create, edit, deactivate and switch an app's orchestrator."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, status

from vap.api.deps import SessionDep
from vap.schemas.agent import AgentCreate, AgentRead, AgentUpdate, OrchestratorSwitch
from vap.services import agent_service as service
from vap.services.template_service import TemplateNotFound

router = APIRouter(tags=["admin-agents"])

_NOT_FOUND = {
    service.AgentNotFound: "Agent not found",
    service.AppNotFound: "App not found",
    TemplateNotFound: "Template not found",
}


def _http_error(exc: Exception) -> HTTPException:  # noqa: PLR0911
    """Map a service error to its HTTP response. Anything unknown is re-raised."""
    if type(exc) in _NOT_FOUND:
        return HTTPException(status.HTTP_404_NOT_FOUND, _NOT_FOUND[type(exc)])
    if isinstance(exc, service.InvalidModelParams):
        return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc))
    if isinstance(exc, service.TemplateKindMismatch):
        return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Template kind mismatch")
    if isinstance(exc, service.AgentSlugTaken):
        return HTTPException(status.HTTP_409_CONFLICT, "Agent slug already exists in this app")
    if isinstance(exc, service.InvalidOrchestratorTarget):
        return HTTPException(status.HTTP_409_CONFLICT, "Target must be an active agent of this app")
    if isinstance(exc, service.OrchestratorConflict):
        return HTTPException(status.HTTP_409_CONFLICT, str(exc))
    raise exc


_HANDLED = (
    service.AgentNotFound,
    service.AppNotFound,
    TemplateNotFound,
    service.TemplateKindMismatch,
    service.AgentSlugTaken,
    service.OrchestratorConflict,
    service.InvalidOrchestratorTarget,
    service.InvalidModelParams,
)


@router.get("/apps/{app_id}/agents", response_model=list[AgentRead])
async def list_agents(app_id: UUID, session: SessionDep, include_inactive: bool = False) -> list[AgentRead]:
    """List an app's agents. Deactivated agents appear only when include_inactive is true.
    Answers 404 if the app does not exist.
    """
    try:
        agents = await service.list_agents(session, app_id, include_inactive)
        return [AgentRead.model_validate(a) for a in agents]
    except _HANDLED as exc:
        raise _http_error(exc) from exc


@router.post("/apps/{app_id}/agents", response_model=AgentRead, status_code=status.HTTP_201_CREATED)
async def create_agent(
    app_id: UUID, data: AgentCreate, session: SessionDep, request: Request
) -> AgentRead:
    """Create an agent in an app. Answers 409 when the slug is taken or the app already has an orchestrator,
    and 422 for an unknown voice speaker or a reasoning level the model does not support.
    """
    try:
        catalog = request.app.state.model_catalog
        return AgentRead.model_validate(await service.create_agent(session, app_id, data, catalog))
    except _HANDLED as exc:
        raise _http_error(exc) from exc


@router.post("/apps/{app_id}/orchestrator", response_model=AgentRead)
async def switch_orchestrator(app_id: UUID, data: OrchestratorSwitch, session: SessionDep) -> AgentRead:
    """Make an active agent of this app its orchestrator. The previous orchestrator stops being one."""
    try:
        return AgentRead.model_validate(await service.switch_orchestrator(session, app_id, data.agent_id))
    except _HANDLED as exc:
        raise _http_error(exc) from exc


@router.get("/agents/{agent_id}", response_model=AgentRead)
async def get_agent(agent_id: UUID, session: SessionDep) -> AgentRead:
    """Return one agent by id."""
    try:
        return AgentRead.model_validate(await service.get_agent(session, agent_id))
    except _HANDLED as exc:
        raise _http_error(exc) from exc


@router.patch("/agents/{agent_id}", response_model=AgentRead)
async def update_agent(
    agent_id: UUID, data: AgentUpdate, session: SessionDep, request: Request
) -> AgentRead:
    """Edit an agent. Changing instructions, tone, model or voice creates a new version number."""
    try:
        catalog = request.app.state.model_catalog
        return AgentRead.model_validate(await service.update_agent(session, agent_id, data, catalog))
    except _HANDLED as exc:
        raise _http_error(exc) from exc


@router.delete("/agents/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_agent(agent_id: UUID, session: SessionDep) -> None:
    """Deactivate an agent; its history is kept. The app's orchestrator cannot be deactivated (409):
    switch the orchestrator first.
    """
    try:
        await service.deactivate_agent(session, agent_id)
    except _HANDLED as exc:
        raise _http_error(exc) from exc
