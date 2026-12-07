"""Optional Langfuse tracing. It is on only when both Langfuse keys are set. Otherwise init_tracing
returns None and callers skip tracing."""

import asyncio

import structlog
from langfuse import Langfuse

from vap.core.config import Settings

log = structlog.get_logger()


async def init_tracing(settings: Settings) -> Langfuse | None:
    """Create the Langfuse client, or return None when keys are missing.
    A failed auth check is logged, not raised, so the app still starts.
    """
    if not settings.langfuse_enabled:
        log.info("tracing.disabled", reason="langfuse keys not set")
        return None
    public, secret = settings.langfuse_public_key, settings.langfuse_secret_key
    if public is None or secret is None:  # langfuse_enabled guarantees both; narrows types
        return None
    client = Langfuse(
        public_key=public.get_secret_value(),
        secret_key=secret.get_secret_value(),
        host=settings.langfuse_host,
        environment=settings.env,
    )
    try:
        ok = await asyncio.to_thread(client.auth_check)
    except Exception as exc:  # noqa: BLE001 - network/auth failure must not stop boot
        log.warning("tracing.auth_check_failed", error=type(exc).__name__)  # str(exc) dumps response headers
        return client
    log.info("tracing.ready" if ok else "tracing.auth_rejected", host=settings.langfuse_host)
    return client


async def shutdown_tracing(client: Langfuse | None) -> None:
    """Flush pending traces and close the client. Does nothing when tracing is off."""
    if client is not None:
        await asyncio.to_thread(client.shutdown)
