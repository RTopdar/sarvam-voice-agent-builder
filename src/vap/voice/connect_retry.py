"""Backoff for opening a provider socket only: nothing is ever re-sent, so no speech is replayed."""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack
from typing import Any

from sarvamai.core.api_error import ApiError
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential
from websockets.exceptions import WebSocketException

CONNECT_ATTEMPTS = 3


def _is_transient(exc: BaseException) -> bool:
    """True for errors worth another connect attempt: 429, 5xx, and socket or network errors."""
    if isinstance(exc, ApiError):  # a rejected handshake; a bad key stays bad
        return exc.status_code == 429 or (exc.status_code or 0) >= 500
    return isinstance(exc, OSError | WebSocketException)


# a caller is waiting on the line: short backoff, and AudioIn adds its own utterance retry on top
@retry(
    retry=retry_if_exception(_is_transient),
    stop=stop_after_attempt(CONNECT_ATTEMPTS),
    wait=wait_exponential(multiplier=0.25, max=1),
    reraise=True,
)
async def open_socket(stack: AsyncExitStack, connect: Callable[[], AbstractAsyncContextManager[Any]]) -> Any:
    """Open a socket and register it on `stack` so the stack closes it. Only the connect is retried."""
    return await stack.enter_async_context(connect())
