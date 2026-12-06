from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, ConfigDict, EmailStr, Field, StringConstraints, model_validator

from vap.core.sarvam_langs import SupportedLanguage
from vap.schemas.base import StrictModel

# StrictModel trims strings; a password must be kept byte for byte
Password = Annotated[str, StringConstraints(min_length=8, max_length=128, strip_whitespace=False)]

Email = Annotated[EmailStr, AfterValidator(str.lower)]


class UserCreate(StrictModel):
    email: Email
    password: Password
    full_name: Annotated[str, Field(min_length=1, max_length=200)] | None = None


class UserUpdate(StrictModel):
    full_name: Annotated[str, Field(min_length=1, max_length=200)] | None = None
    password: Password | None = None
    preferred_language: SupportedLanguage | None = None

    @model_validator(mode="after")
    def _not_empty(self) -> "UserUpdate":
        if not self.model_fields_set:
            raise ValueError("no fields to update")
        return self


class UserRead(StrictModel):
    model_config = ConfigDict(from_attributes=True, strict=False)

    id: UUID
    email: str
    full_name: str | None
    is_active: bool
    is_superuser: bool
    preferred_language: str | None
    created_at: datetime


class RefreshRequest(StrictModel):
    refresh_token: str


class TokenPair(StrictModel):
    model_config = ConfigDict(strict=False)

    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105
