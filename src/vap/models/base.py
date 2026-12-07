"""Base for database tables: every table gets a UUID primary key and created_at / updated_at
timestamps (IdTimestamps). Times are stored with their timezone."""

from datetime import UTC, datetime
from uuid import UUID

import uuid_utils
from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    """Current time in UTC, timezone-aware. Used as the default for timestamps."""
    return datetime.now(UTC)


def new_id() -> UUID:
    """uuid7: time-sortable. Stdlib uuid has no v7 before Python 3.14."""
    return UUID(str(uuid_utils.uuid7()))


class IdTimestamps(SQLModel):
    """Fields shared by every table. Inherit alongside `table=True` models."""

    id: UUID = Field(default_factory=new_id, primary_key=True)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utcnow},
    )
