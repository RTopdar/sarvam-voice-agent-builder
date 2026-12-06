from datetime import datetime
from uuid import UUID

from sqlalchemy import Column, DateTime, UniqueConstraint
from sqlalchemy.types import JSON
from sqlmodel import Field

from vap.models.base import IdTimestamps
from vap.models.enums import ConnectorStatus, ConnectorType


class Connector(IdTimestamps, table=True):
    __tablename__ = "connector"  # type: ignore

    owner_id: UUID = Field(foreign_key="user.id", index=True)
    name: str
    type: ConnectorType
    config: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    encrypted_secrets: str | None = None
    status: ConnectorStatus = ConnectorStatus.active
    last_health_check_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    last_error: str | None = None


class Tool(IdTimestamps, table=True):
    __tablename__ = "tool"  # type: ignore
    __table_args__ = (UniqueConstraint("connector_id", "name"),)

    connector_id: UUID = Field(foreign_key="connector.id", index=True, ondelete="CASCADE")
    name: str
    description: str
    input_schema: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    is_retrieval: bool = False
    is_enabled: bool = True
