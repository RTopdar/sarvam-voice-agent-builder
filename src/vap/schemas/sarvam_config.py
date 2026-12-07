"""Sarvam model and voice settings, as they are stored on an agent."""

import re
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from vap.schemas.base import StrictModel

_V4_SPEAKER = re.compile(r"^[a-z]+_[a-z]{2,4}(_[a-z]+)+$")
_V3_SPEAKER = re.compile(r"^[a-z]+$")


class ModelParams(StrictModel):
    """Keyword args ChatSarvam accepts as agent config."""

    temperature: Annotated[float, Field(ge=0, le=2)] | None = None
    top_p: Annotated[float, Field(ge=0, le=1)] | None = None
    max_tokens: Annotated[int, Field(ge=1, le=131_072)] | None = None
    reasoning_effort: Annotated[str, Field(min_length=1, max_length=20)] | None = None


class VoiceConfig(StrictModel):
    """The agent's voice: TTS model, speaker, and optional pace, pitch and loudness.
    pitch and loudness are accepted only for bulbul:v4-flash.
    """
    model: Literal["bulbul:v4-flash", "bulbul:v3"]
    speaker: str
    pace: Annotated[float, Field(ge=0.5, le=2.0)] | None = None
    pitch: Annotated[float, Field(ge=-0.5, le=0.5)] | None = None
    loudness: Annotated[float, Field(ge=0.1, le=2.5)] | None = None

    @model_validator(mode="after")
    def _pair_model_and_speaker(self) -> Self:
        is_v4 = self.model == "bulbul:v4-flash"
        if not (_V4_SPEAKER if is_v4 else _V3_SPEAKER).match(self.speaker):
            raise ValueError(f"speaker {self.speaker!r} is not valid for model {self.model!r}")
        if not is_v4 and (self.pitch is not None or self.loudness is not None):
            raise ValueError("pitch and loudness are only supported on bulbul:v4-flash")
        return self
