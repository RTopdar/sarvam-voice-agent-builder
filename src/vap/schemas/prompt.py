from typing import Annotated, Literal
from uuid import UUID

from pydantic import ConfigDict, Field

from vap.schemas.base import StrictModel


class PromptPreviewRequest(StrictModel):
    model_config = ConfigDict(strict=False)

    app_id: UUID
    instructions: Annotated[str, Field(max_length=20_000)]
    tone: Annotated[str, Field(max_length=2_000)]


class LayerRead(StrictModel):
    name: str
    text_chars: int
    tokens: int


class PromptPreview(StrictModel):
    layers: list[LayerRead]
    total_tokens: int
    encoding: Literal["o200k_base"] = "o200k_base"
    estimate: Literal[True] = True
