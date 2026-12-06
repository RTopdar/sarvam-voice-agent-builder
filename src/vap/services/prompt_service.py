from dataclasses import dataclass
from functools import cache
from uuid import UUID

import tiktoken
from sqlalchemy.ext.asyncio import AsyncSession

from vap.prompts.platform import PLATFORM_RULES
from vap.repositories import apps as repo
from vap.schemas.prompt import LayerRead, PromptPreview
from vap.services.app_service import AppNotFound

ENCODING = "o200k_base"


@dataclass(frozen=True)
class Layer:
    name: str
    text: str
    tokens: int


@cache
def _encoder() -> tiktoken.Encoding:
    return tiktoken.get_encoding(ENCODING)


def count_tokens(text: str) -> int:
    return len(_encoder().encode(text))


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
    layers = compose_static_layers(app.general_instruction, instructions, tone)
    return PromptPreview(
        layers=[LayerRead(name=la.name, text_chars=len(la.text), tokens=la.tokens) for la in layers],
        total_tokens=sum(la.tokens for la in layers),
    )
