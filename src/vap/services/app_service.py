"""App management: create, read, edit and deactivate apps. Reads also report each app's agent count and
whether it is ready for calls."""

from collections.abc import Sequence
from uuid import UUID

import structlog
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from vap.core.retry import db_retry
from vap.models.app import App
from vap.repositories import apps as repo
from vap.schemas.app import AppCreate, AppRead, AppUpdate

log = structlog.get_logger()


class AppNotFound(Exception):
    """No app with that id."""
    pass


class AppSlugTaken(Exception):
    """Another app already uses that slug."""
    pass


@db_retry
async def list_apps(session: AsyncSession, include_inactive: bool) -> list[AppRead]:
    """List apps, oldest first. Inactive apps are included only when include_inactive is true."""
    apps = await repo.list_apps(session, include_inactive)
    return await _to_reads(session, apps)


@db_retry
async def get_app(session: AsyncSession, app_id: UUID) -> AppRead:
    """Return one app with its agent count and readiness. Raises AppNotFound."""
    return (await _to_reads(session, [await _load(session, app_id)]))[0]


async def create_app(session: AsyncSession, data: AppCreate) -> AppRead:
    """Create an app. Raises AppSlugTaken if the slug is already used."""
    app = App(**data.model_dump())
    session.add(app)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise AppSlugTaken from exc
    log.info("app.created", app_id=str(app.id))
    return (await _to_reads(session, [app]))[0]


async def update_app(session: AsyncSession, app_id: UUID, data: AppUpdate) -> AppRead:
    """Apply the given fields to an app. Raises AppNotFound if it does not exist."""
    app = await _load(session, app_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(app, field, value)
    session.add(app)
    await session.commit()
    log.info("app.updated", app_id=str(app_id))
    return (await _to_reads(session, [app]))[0]


async def deactivate_app(session: AsyncSession, app_id: UUID) -> None:
    """Deactivate an app. Its data is kept; calls to an inactive app are refused."""
    app = await _load(session, app_id)
    app.is_active = False
    session.add(app)
    await session.commit()
    log.info("app.deactivated", app_id=str(app_id))


async def _load(session: AsyncSession, app_id: UUID) -> App:
    app = await repo.get_app(session, app_id)
    if app is None:
        raise AppNotFound
    return app


async def _to_reads(session: AsyncSession, apps: Sequence[App]) -> list[AppRead]:
    """Add agent counts and readiness to a batch of apps, using two queries for the whole batch."""
    counts = await repo.count_active_agents(session, [app.id for app in apps])
    orchestrator_ids = [a.orchestrator_agent_id for a in apps if a.orchestrator_agent_id]
    owners = await repo.orchestrator_owners(session, orchestrator_ids)
    return [
        AppRead.model_validate(
            {
                **app.model_dump(),
                "agent_count": counts.get(app.id, 0),
                # ready means the app's orchestrator is still an active agent of this same app
                "ready": app.orchestrator_agent_id is not None
                and owners.get(app.orchestrator_agent_id) == app.id,
            }
        )
        for app in apps
    ]
