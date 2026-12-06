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

ENCODING = "o200k_base"
ENCODER_LOCK_TIMEOUT_S = 5
REQUEST_TOKENIZER_TIMEOUT_S = 10


@dataclass(frozen=True)
class Layer:
    name: str
    text: str
    tokens: int


class TokenizerUnavailable(Exception):
    pass


_encoder_cache: tiktoken.Encoding | None = None
_encoder_lock = threading.Lock()


def _encoder() -> tiktoken.Encoding:
    global _encoder_cache
    if _encoder_cache is not None:
        return _encoder_cache
    if not _encoder_lock.acquire(timeout=ENCODER_LOCK_TIMEOUT_S):
        raise TokenizerUnavailable("encoder load in progress")
    try:
        if _encoder_cache is None:
            try:
                _encoder_cache = tiktoken.get_encoding(ENCODING)
            except Exception as exc:
                raise TokenizerUnavailable from exc
        return _encoder_cache
    finally:
        _encoder_lock.release()


def warm_encoder() -> None:
    _encoder()


def count_tokens(text: str) -> int:
    return len(_encoder().encode(text, disallowed_special=()))


def compose_static_layers(app_instruction: str, instructions: str, tone: str) -> list[Layer]:
    parts = [
        ("platform", PLATFORM_RULES),
        ("app", app_instruction),
        ("agent", instructions),
        ("tone", tone),
    ]
    return [Layer(n, t, count_tokens(t)) for n, t in parts if t.strip()]


async def build_preview(session: AsyncSession, app_id: UUID, instructions: str, tone: str) -> PromptPreview:
    app = await repo.get_app(session, app_id)
    if app is None:
        raise AppNotFound
    try:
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
