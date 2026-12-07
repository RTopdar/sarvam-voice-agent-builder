"""Request and response shapes for the prompt preview, which shows how many tokens each part uses."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import ConfigDict, Field

from vap.schemas.base import StrictModel


class PromptPreviewRequest(StrictModel):
    """Preview the prompt for one app with a draft instruction and tone. Nothing is saved."""
    model_config = ConfigDict(strict=False)

    app_id: UUID
    instructions: Annotated[str, Field(max_length=20_000)]
    tone: Annotated[str, Field(max_length=2_000)]


class LayerRead(StrictModel):
    """One part of the prompt (platform, app, agent or tone) with its size."""
    name: str
    text_chars: int
    tokens: int


class PromptPreview(StrictModel):
    """Token count per prompt part. Counts are estimates from the o200k tokenizer, not Sarvam's own count."""
    layers: list[LayerRead]
    total_tokens: int
    encoding: Literal["o200k_base"] = "o200k_base"
    estimate: Literal[True] = True
