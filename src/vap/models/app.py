"""Apps: the product a caller talks to, for example one bank's support line."""

from uuid import UUID

from sqlmodel import Field

from vap.models.base import IdTimestamps


class App(IdTimestamps, table=True):
    """One app. It can take calls once it has an active orchestrator agent (see App readiness in
    services/app_service.py).
    """
    __tablename__ = "app"  # type: ignore

    name: str
    slug: str = Field(unique=True, index=True)
    general_instruction: str = ""
    default_language: str = "en-IN"
    # no FK: avoids an app<->agent cycle; validated in the service layer
    orchestrator_agent_id: UUID | None = None
    # how many earlier messages (caller and agent) are sent to the model on each turn
    history_window: int = 20
    is_active: bool = True
