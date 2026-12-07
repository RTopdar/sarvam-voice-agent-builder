"""Application factory. create_app() wires logging, routes, error handlers and the
startup/shutdown hook that owns the shared resources: database engine, Sarvam clients, tokenizer, tracing."""

import asyncio
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import structlog
from fastapi import FastAPI
from sqlalchemy import text

from vap.api.deps import SessionDep
from vap.api.middleware import RequestContextMiddleware
from vap.api.v1.router import api_router
from vap.core.config import Settings, get_settings
from vap.core.errors import register_error_handlers
from vap.core.logging import setup_logging
from vap.core.tracing import init_tracing, shutdown_tracing
from vap.db.engine import make_engine, make_session_factory
from vap.services.model_catalog import ModelCatalog
from vap.services.prompt_service import TokenizerUnavailable, warm_encoder
from vap.voice.stubs import providers_for

log = structlog.get_logger()

# a slow tokenizer load is logged and skipped, not fatal at boot
TOKENIZER_WARM_TIMEOUT_S = 10
# timeout for the shared HTTP client that fetches the Sarvam model list
SARVAM_HTTP_TIMEOUT_S = 5


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI app. Settings default to the environment (see core/config.py)."""
    settings = settings or get_settings()
    setup_logging(settings.log_level, json_logs=settings.env == "prod")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Open shared resources at startup and close them at shutdown.
        A missing Sarvam key does not stop boot; voice calls then close with code 1011.
        """
        engine = make_engine(settings.database_url)
        app.state.settings = settings
        app.state.engine = engine
        app.state.session_factory = make_session_factory(engine)
        app.state.langfuse = await init_tracing(settings)
        try:
            app.state.providers = providers_for(settings)
        except ValueError as exc:  # no Sarvam key: the app still boots, calls close with 1011
            app.state.providers = None
            log.warning("voice.providers_unavailable", error=str(exc))
        http_client = httpx.AsyncClient(timeout=SARVAM_HTTP_TIMEOUT_S)
        app.state.model_catalog = ModelCatalog(http_client)
        try:
            # on timeout the worker thread may keep running in the background; acceptable
            await asyncio.wait_for(asyncio.to_thread(warm_encoder), TOKENIZER_WARM_TIMEOUT_S)
        except (TokenizerUnavailable, TimeoutError) as exc:
            log.warning("tokenizer.warm_failed", error=type(exc).__name__)
        log.info("app.started", env=settings.env)
        yield
        # each close still runs if an earlier one raises
        try:
            await http_client.aclose()
        finally:
            try:
                await shutdown_tracing(app.state.langfuse)
            finally:
                await engine.dispose()
        log.info("app.stopped")

    # prod serves no interactive docs or schema
    app = FastAPI(
        title="Voice Agent Platform",
        lifespan=lifespan,
        docs_url=None if settings.env == "prod" else "/docs",
        redoc_url=None if settings.env == "prod" else "/redoc",
        openapi_url=None if settings.env == "prod" else "/openapi.json",
    )
    # shortcut: per-process count; move to Postgres/Redis when running more than one worker
    app.state.active_calls = 0
    app.state.preauth_sockets = 0
    app.state.user_calls = Counter()
    register_error_handlers(app)
    app.add_middleware(RequestContextMiddleware)
    app.include_router(api_router)

    @app.get("/health", tags=["meta"])
    async def health(session: SessionDep) -> dict[str, str]:
        """Liveness check: confirms the database answers. Reports whether tracing is on."""
        await session.execute(text("SELECT 1"))
        return {"status": "ok", "tracing": "on" if app.state.langfuse else "off"}

    return app
