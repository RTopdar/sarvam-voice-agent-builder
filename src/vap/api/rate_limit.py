import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from vap.api.deps import SettingsDep

WINDOW_S = 60
MAX_HITS = 10

# shortcut: per-process memory keyed by client IP, so N workers allow N x MAX_HITS and a proxy hides the real
# IP; move to a shared store (Redis) and trusted X-Forwarded-For when running more than one process.
_hits: dict[str, deque[float]] = defaultdict(deque)
SWEEP_ABOVE = 1000


def _sweep(now: float) -> None:
    for key in [k for k, w in _hits.items() if not w or now - w[-1] > WINDOW_S]:
        del _hits[key]


def reset() -> None:
    _hits.clear()


async def limit_auth(request: Request, settings: SettingsDep) -> None:
    if not settings.rate_limit_enabled:
        return
    key = f"{request.url.path}|{request.client.host if request.client else 'unknown'}"
    now = time.monotonic()
    if len(_hits) > SWEEP_ABOVE:
        _sweep(now)
    window = _hits[key]
    while window and now - window[0] > WINDOW_S:
        window.popleft()
    if len(window) >= MAX_HITS:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts", {"Retry-After": str(WINDOW_S)}
        )
    window.append(now)
