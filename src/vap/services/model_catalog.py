"""Sarvam's chat model list, fetched over HTTP and cached in memory for five minutes. If a refresh fails
after an earlier successful fetch, the old list is served and flagged as stale."""

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx
import structlog
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from vap.core.config import Settings
from vap.models.enums import PriceUnit
from vap.schemas.models_catalog import ModelInfo, ModelOption, ReasoningRead
from vap.services.price_service import active_prices

log = structlog.get_logger()

# Sarvam's model catalog endpoint
MODELS_URL = "https://api.sarvam.ai/v2/models"
REASONING_WARNING = (
    "Reasoning is on by default: reasoning tokens are billed as output and add thinking time."
)


def _is_transient_http(exc: BaseException) -> bool:
    """True for network errors and HTTP 5xx responses, which get one retry. Other HTTP errors fail at once."""
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code >= 500
    return isinstance(exc, httpx.TransportError)


class CatalogUnavailable(Exception):
    """The model list cannot be fetched and nothing is cached yet."""
    pass


@dataclass(frozen=True)
class CatalogResult:
    """The models, and whether they come from an earlier fetch (stale)."""
    models: list[ModelInfo]
    stale: bool


def _parse(payload: object) -> list[ModelInfo]:
    """Keep the chat models that support tools. Bad entries are skipped and logged. Raises ValueError if
    nothing
    usable is left.
    """
    entries = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(entries, list):
        raise ValueError("unexpected catalog shape")
    models: list[ModelInfo] = []
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("type") != "chat":
            continue
        if entry.get("supports_tools") is not True:
            continue
        try:
            models.append(ModelInfo.model_validate(entry))
        except ValidationError:
            log.warning("model_catalog.entry_skipped", model_id=str(entry.get("id")))
    if not models:
        raise ValueError("no usable chat models")
    return models


class ModelCatalog:
    """Caches the model list. Concurrent callers wait for one shared fetch instead of each calling Sarvam."""
    def __init__(
        self,
        client: httpx.AsyncClient,
        ttl_seconds: int = 300,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._ttl = ttl_seconds
        self._clock = clock
        self._lock = asyncio.Lock()
        self._models: list[ModelInfo] | None = None
        self._fetched_at = 0.0
        self._generation = 0

    def _fresh(self) -> bool:
        return self._models is not None and self._clock() - self._fetched_at < self._ttl

    async def get(self, refresh: bool = False) -> CatalogResult:
        """Return the cached models, fetching them if the cache is empty, expired or refresh is true."""
        if not refresh and self._models is not None and self._fresh():
            return CatalogResult(self._models, stale=False)
        generation = self._generation
        async with self._lock:
            # another waiter already refreshed while we queued: reuse, don't stampede
            if self._models is not None and self._generation != generation:
                return CatalogResult(self._models, stale=False)
            try:
                models = await self._fetch()
            except (httpx.HTTPError, ValueError) as exc:
                log.warning("model_catalog.fetch_failed", error=type(exc).__name__)
                if self._models is None:
                    raise CatalogUnavailable from exc
                return CatalogResult(self._models, stale=True)
            self._models, self._fetched_at = models, self._clock()
            self._generation += 1
            return CatalogResult(models, stale=False)

    @retry(
        retry=retry_if_exception(_is_transient_http),
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=0.3, max=2),
        reraise=True,
    )
    async def _fetch(self) -> list[ModelInfo]:
        response = await self._client.get(MODELS_URL)
        response.raise_for_status()
        return _parse(response.json())  # JSONDecodeError is a ValueError


def _warnings(model: ModelInfo) -> list[str]:
    """Warnings shown to admins for one model: reasoning on by default, beta, or provisioned access only."""
    warnings = []
    if model.reasoning is not None and model.reasoning.default_on:
        warnings.append(REASONING_WARNING)
    if model.beta:
        warnings.append("Beta model")
    if model.access == "provisioned":
        warnings.append("Provisioned throughput required")
    return warnings


async def list_options(
    session: AsyncSession, catalog: ModelCatalog, settings: Settings, refresh: bool
) -> list[ModelOption]:
    """Build the admin options: each model with its active prices, price_known (both token prices exist)
    and its warnings.
    """
    result = await catalog.get(refresh)
    today = datetime.now(UTC).date()  # same day as ledger_service
    options = []
    for model in result.models:
        prices = await active_prices(session, model.id, today, settings.sarvam_plan_tier)
        options.append(
            ModelOption(
                **model.model_dump(exclude={"reasoning"}),
                reasoning=(
                    ReasoningRead.model_validate(model.reasoning.model_dump())
                    if model.reasoning
                    else None
                ),
                prices=prices,
                price_known=PriceUnit.token_in in prices and PriceUnit.token_out in prices,
                warnings=_warnings(model),
                stale=result.stale,
            )
        )
    return options
