"""Token counting for the prompt preview and for the prompt built at the start of a call. All counts use
one shared o200k tokenizer and are estimates."""

import asyncio
import threading
from dataclasses import dataclass
from uuid import UUID

import tiktoken
from sqlalchemy.ext.asyncio import AsyncSession

from vap.prompts.platform import PLATFORM_RULES
from vap.repositories import apps as repo
from vap.schemas.prompt import LayerRead, PromptPreview
from vap.services.app_service import AppNotFound

# counts are estimates, not Sarvam's own token count
ENCODING = "o200k_base"
# how long a thread waits for another thread that is loading the tokenizer
ENCODER_LOCK_TIMEOUT_S = 5
# per preview request, so a slow load cannot hang the admin page
REQUEST_TOKENIZER_TIMEOUT_S = 10


@dataclass(frozen=True)
class Layer:
    """One named part of the prompt, with its text and its token count."""
    name: str
    text: str
    tokens: int


class TokenizerUnavailable(Exception):
    """The tokenizer could not be loaded, or loading took too long."""
    pass


_encoder_cache: tiktoken.Encoding | None = None
_encoder_lock = threading.Lock()


def _encoder() -> tiktoken.Encoding:
    """Return the shared tokenizer, loading it on first use. Thread-safe. Raises TokenizerUnavailable if
    loading fails or waits too long.
    """
    global _encoder_cache
    if _encoder_cache is not None:
        return _encoder_cache
    if not _encoder_lock.acquire(timeout=ENCODER_LOCK_TIMEOUT_S):
        raise TokenizerUnavailable("encoder load in progress")
    try:
        # another thread may have loaded it while this one waited for the lock
        if _encoder_cache is None:
            try:
                _encoder_cache = tiktoken.get_encoding(ENCODING)
            except Exception as exc:
                raise TokenizerUnavailable from exc
        return _encoder_cache
    finally:
        _encoder_lock.release()


def warm_encoder() -> None:
    """Load the tokenizer now, so the first request does not pay for it. Called at startup."""
    _encoder()


def count_tokens(text: str) -> int:
    """Number of tokens in the text."""
    # text may contain strings such as <|endoftext|>; count them as ordinary text, not as errors
    return len(_encoder().encode(text, disallowed_special=()))


def compose_static_layers(app_instruction: str, instructions: str, tone: str) -> list[Layer]:
    """Split the static prompt into platform, app, agent and tone layers, dropping blank ones."""
    parts = [
        ("platform", PLATFORM_RULES),
        ("app", app_instruction),
        ("agent", instructions),
        ("tone", tone),
    ]
    return [Layer(n, t, count_tokens(t)) for n, t in parts if t.strip()]


async def build_preview(session: AsyncSession, app_id: UUID, instructions: str, tone: str) -> PromptPreview:
    """Token breakdown for the admin prompt preview. Saves nothing."""
    app = await repo.get_app(session, app_id)
    if app is None:
        raise AppNotFound
    try:
        # the counting thread cannot be stopped; a timeout only abandons the wait for it
        layers = await asyncio.wait_for(
            asyncio.to_thread(compose_static_layers, app.general_instruction, instructions, tone),
            REQUEST_TOKENIZER_TIMEOUT_S,
        )
    except TimeoutError as exc:
        raise TokenizerUnavailable("tokenizer timed out") from exc
    return PromptPreview(
        layers=[LayerRead(name=la.name, text_chars=len(la.text), tokens=la.tokens) for la in layers],
        total_tokens=sum(la.tokens for la in layers),
    )
