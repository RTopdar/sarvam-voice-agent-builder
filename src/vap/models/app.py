from uuid import UUID

from sqlmodel import Field

from vap.models.base import IdTimestamps


class App(IdTimestamps, table=True):
    __tablename__ = "app"  # type: ignore

    name: str
    slug: str = Field(unique=True, index=True)
    general_instruction: str = ""
    default_language: str = "en-IN"
    # no FK: avoids an app<->agent cycle; validated in the service layer
    orchestrator_agent_id: UUID | None = None
    history_window: int = 20
    is_active: bool = True
