"""Common base class for every request and response model."""

from pydantic import BaseModel, ConfigDict


class StrictModel(BaseModel):
    """Base for every API payload: unknown fields rejected, strings trimmed, no silent coercion."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
