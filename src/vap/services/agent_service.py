"""Agent management: create, edit, deactivate and switch the orchestrator. Enforces the rules a database
constraint cannot express: valid speakers and reasoning levels, copied templates and one orchestrator per
app."""

from uuid import UUID

import structlog
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.retry import db_retry
from vap.core.sarvam_voices import is_known_speaker
from vap.models.agent import Agent
from vap.models.app import App
from vap.models.enums import TemplateKind
from vap.repositories import agents as repo
from vap.repositories import apps as app_repo
from vap.schemas.agent import AgentCreate, AgentUpdate
from vap.schemas.sarvam_config import VoiceConfig
from vap.services.app_service import AppNotFound
from vap.services.model_catalog import CatalogUnavailable, ModelCatalog
from vap.services.template_service import load_template

log = structlog.get_logger()

VERSIONED_FIELDS = ("instructions", "tone", "model_name", "model_params", "languages", "voice")


class AgentNotFound(Exception):
    """No agent with that id."""
    pass


class TemplateKindMismatch(Exception):
    """The template is of the other kind: instructions were expected, or tone, or the reverse."""
    pass


class AgentSlugTaken(Exception):
    """The slug is already used in this app, by an active or a deactivated agent."""
    pass


class OrchestratorConflict(Exception):
    """The change would leave the app with two orchestrators, or deactivate its only one."""
    pass


class InvalidOrchestratorTarget(Exception):
    """The chosen agent is inactive or belongs to a different app."""
    pass


class InvalidModelParams(Exception):
    """The model does not support the requested reasoning level, or the voice speaker is unknown."""
    pass


async def _check_reasoning_effort(catalog: ModelCatalog | None, model_name: str, effort: str | None) -> None:
    """Reject a reasoning level the model does not support. Skipped when the catalog is down or the model
    is not listed."""
    if effort is None or catalog is None:
        return
    try:
        models = (await catalog.get()).models
    except CatalogUnavailable:
        log.warning("agent.reasoning_check_skipped", model_name=model_name)
        return
    model = next((m for m in models if m.id == model_name), None)
    if model is None:  # provisioned or unlisted models are allowed
        return
    if model.reasoning is None:
        raise InvalidModelParams(f"Model {model_name} does not support reasoning_effort")
    allowed = model.reasoning.efforts
    if allowed and effort not in allowed:
        raise InvalidModelParams(f"reasoning_effort must be one of: {', '.join(allowed)}")


def _check_speaker(voice: VoiceConfig) -> None:
    """Reject a speaker that is not in the static voice catalog for the chosen voice model."""
    if not is_known_speaker(voice.model, voice.speaker):
        raise InvalidModelParams(f"Speaker {voice.speaker} is not a known {voice.model} voice")


@db_retry
async def list_agents(session: AsyncSession, app_id: UUID, include_inactive: bool) -> list[Agent]:
    """List an app's agents, optionally including deactivated ones. Raises AppNotFound for an unknown app.
    Read only, so it is safe to retry.
    """
    await _require_app(session, app_id)
    return await repo.list_agents(session, app_id, include_inactive)


async def _load(session: AsyncSession, agent_id: UUID) -> Agent:
    """Fetch an agent or raise AgentNotFound."""
    agent = await repo.get_agent(session, agent_id)
    if agent is None:
        raise AgentNotFound
    return agent


get_agent = db_retry(_load)  # for callers that own the transaction


async def create_agent(
    session: AsyncSession, app_id: UUID, data: AgentCreate, catalog: ModelCatalog | None
) -> Agent:
    """Create an agent in an app. Template text is copied in when no text is typed. The app row is locked
    when the agent may become the orchestrator, so two creates cannot race each other.
    """
    await _check_reasoning_effort(catalog, data.model_name, data.model_params.reasoning_effort)
    _check_speaker(data.voice)
    # lock the app row before checking for an existing orchestrator
    app = await _require_app(session, app_id, lock=data.is_orchestrator)
    instructions_id = data.instructions_template_id
    instructions_body = await _template_body(session, instructions_id, TemplateKind.instructions)
    tone_body = await _template_body(session, data.tone_template_id, TemplateKind.tone)
    if data.is_orchestrator and await repo.active_orchestrator(session, app_id):
        raise OrchestratorConflict("App already has an orchestrator")
    if await repo.slug_exists(session, app_id, data.slug):
        raise AgentSlugTaken
    fields = data.model_dump(exclude={"instructions_template_id", "tone_template_id"}, exclude_none=True)
    # the template text is used only when no instructions were typed
    copied = not fields["instructions"] and instructions_body is not None
    fields["instructions"] = fields["instructions"] or instructions_body or ""
    fields["tone"] = fields["tone"] or tone_body or ""
    source_id = instructions_id if copied else None
    agent = Agent(**fields, app_id=app_id, source_template_id=source_id)
    session.add(agent)
    try:
        # flush now so a slug or orchestrator clash raises inside this try block
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise _classify(exc) from exc
    if agent.is_orchestrator:
        app.orchestrator_agent_id = agent.id
        session.add(app)
    await session.commit()
    log.info("agent.created", agent_id=str(agent.id), app_id=str(app_id))
    return agent


@db_retry
async def update_agent(
    session: AsyncSession, agent_id: UUID, data: AgentUpdate, catalog: ModelCatalog
) -> Agent:
    """Apply a partial update. The version number goes up only when a versioned field actually changes."""
    agent = await _load(session, agent_id)
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if "model_params" in changes or "model_name" in changes:
        params = changes.get("model_params", agent.model_params)
        await _check_reasoning_effort(
            catalog, changes.get("model_name", agent.model_name), params.get("reasoning_effort")
        )
    # an unchanged voice may be resent even if Sarvam has since dropped its speaker
    if data.voice is not None and changes["voice"] != agent.voice:
        _check_speaker(data.voice)
    # resending the same value does not create a new version
    if any(getattr(agent, f) != changes[f] for f in VERSIONED_FIELDS if f in changes):
        agent.version += 1
    for field, value in changes.items():
        setattr(agent, field, value)
    session.add(agent)
    await session.commit()
    log.info("agent.updated", agent_id=str(agent_id), version=agent.version)
    return agent


@db_retry
async def deactivate_agent(session: AsyncSession, agent_id: UUID) -> None:
    """Deactivate an agent. This is a soft delete, so history keeps working. The app row is locked and the
    agent reloaded first, so a concurrent orchestrator switch cannot slip past the check.
    """
    agent = await _load(session, agent_id)
    await repo.lock_app(session, agent.app_id)
    await session.refresh(agent)
    if agent.is_active and agent.is_orchestrator:
        raise OrchestratorConflict("Set another orchestrator first")
    agent.is_active = False
    session.add(agent)
    await session.commit()
    log.info("agent.deactivated", agent_id=str(agent_id))


@db_retry
async def switch_orchestrator(session: AsyncSession, app_id: UUID, agent_id: UUID) -> Agent:
    """Make the target agent the app's only active orchestrator. The app row stays locked for the whole
    change."""
    app = await _require_app(session, app_id, lock=True)
    target = await _load(session, agent_id)
    if target.app_id != app_id or not target.is_active:
        raise InvalidOrchestratorTarget
    current = await repo.active_orchestrator(session, app_id)
    # already the orchestrator: nothing to change
    if current is not None and current.id == target.id and app.orchestrator_agent_id == target.id:
        return target
    if current is not None and current.id != target.id:
        current.is_orchestrator = False
        session.add(current)
        await session.flush()  # clear the old flag first so the partial unique index is never violated
    target.is_orchestrator = True
    app.orchestrator_agent_id = target.id
    session.add_all([target, app])
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise _classify(exc) from exc
    log.info("app.orchestrator_switched", app_id=str(app_id), agent_id=str(agent_id))
    return target


async def _require_app(session: AsyncSession, app_id: UUID, lock: bool = False) -> App:
    """Fetch the app or raise AppNotFound. With lock=True the row stays locked until the transaction ends."""
    app = await (repo.lock_app if lock else app_repo.get_app)(session, app_id)
    if app is None:
        raise AppNotFound
    return app


def _classify(exc: IntegrityError) -> Exception:
    """Turn a known constraint violation into its domain error. Unknown ones are returned unchanged."""
    message = str(exc.orig)
    if "slug" in message:
        return AgentSlugTaken()
    if "uq_agent_one_active_orchestrator" in message or "agent.app_id" in message:
        return OrchestratorConflict("App already has an orchestrator")
    return exc  # unknown constraint: the global handler maps it by SQLSTATE


async def _template_body(session: AsyncSession, template_id: UUID | None, kind: TemplateKind) -> str | None:
    """Return the text of a template, or None when no template is given. Raises TemplateKindMismatch for
    the wrong kind."""
    if template_id is None:
        return None
    template = await load_template(session, template_id)
    if template.kind != kind:
        raise TemplateKindMismatch
    return template.body
