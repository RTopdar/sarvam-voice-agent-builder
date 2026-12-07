"""In-memory rate limit per client IP and route within 60 seconds: 10 attempts for sign-in and sign-up,
60 for token refresh. Turned off by rate_limit_enabled=false."""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from vap.api.deps import SettingsDep
from vap.core.config import Settings

# sliding window length in seconds
WINDOW_S = 60
# attempts allowed per key inside one window
MAX_HITS = 10
# higher: every open client refreshes on its own, and several can share one IP
REFRESH_MAX_HITS = 60

# shortcut: per-process memory keyed by client IP, so N workers allow N x MAX_HITS and a proxy hides the real
# IP; move to a shared store (Redis) and trusted X-Forwarded-For when running more than one process.
_hits: dict[str, deque[float]] = defaultdict(deque)
# idle keys are pruned once this many exist
SWEEP_ABOVE = 1000


def _sweep(now: float) -> None:
    for key in [k for k, w in _hits.items() if not w or now - w[-1] > WINDOW_S]:
        del _hits[key]


def reset() -> None:
    """Forget all counters. The test suite calls this between cases."""
    _hits.clear()


def _limit(request: Request, settings: Settings, max_hits: int) -> None:
    """Count this attempt, or answer 429 once the window is full. Failed attempts count too."""
    if not settings.rate_limit_enabled:
        return
    key = f"{request.url.path}|{request.client.host if request.client else 'unknown'}"
    now = time.monotonic()
    if len(_hits) > SWEEP_ABOVE:
        _sweep(now)
    window = _hits[key]
    while window and now - window[0] > WINDOW_S:
        window.popleft()
    if len(window) >= max_hits:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts", {"Retry-After": str(WINDOW_S)}
        )
    window.append(now)


async def limit_auth(request: Request, settings: SettingsDep) -> None:
    """Dependency for sign-in and sign-up."""
    _limit(request, settings, MAX_HITS)


async def limit_refresh(request: Request, settings: SettingsDep) -> None:
    """Dependency for token refresh."""
    _limit(request, settings, REFRESH_MAX_HITS)
