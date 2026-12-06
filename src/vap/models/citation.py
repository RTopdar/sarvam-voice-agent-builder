from uuid import UUID

from sqlalchemy import Column
from sqlalchemy.types import JSON
from sqlmodel import Field

from vap.models.base import IdTimestamps


class Citation(IdTimestamps, table=True):
    __tablename__ = "citation"  # type: ignore

    message_id: UUID = Field(foreign_key="message.id", index=True, ondelete="CASCADE")
    source_id: str
    tool_id: UUID | None = Field(default=None, foreign_key="tool.id")
    uri: str
    title: str | None = None
    snippet: str
    # `metadata` is reserved on SQLAlchemy declarative classes.
    source_metadata: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
