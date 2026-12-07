"""Database tables for user accounts and their login sessions (refresh tokens)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel

from vap.models.base import IdTimestamps


class User(IdTimestamps, table=True):
    """A person who can sign in. is_superuser grants the admin API; is_active=False blocks sign-in
    without deleting the user's history.
    """
    __tablename__ = "user"  # type: ignore

    email: str = Field(unique=True, index=True)
    hashed_password: str
    full_name: str | None = None
    is_active: bool = True
    is_superuser: bool = False
    preferred_language: str | None = None


class RefreshToken(SQLModel, table=True):
    """`id` doubles as the JWT `jti`. Only the SHA-256 of the token is stored."""

    __tablename__ = "refresh_token"  # type: ignore

    id: UUID = Field(primary_key=True)
    user_id: UUID = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    token_hash: str
    expires_at: datetime = Field(sa_type=DateTime(timezone=True))
    revoked_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
