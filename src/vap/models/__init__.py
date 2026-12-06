"""Import every table so SQLModel.metadata is complete (Alembic autogenerate relies on it)."""

from vap.models.agent import Agent, AgentLink, AgentTool
from vap.models.citation import Citation
from vap.models.connector import Connector, Tool
from vap.models.conversation import AgentRun, Conversation, Message
from vap.models.user import RefreshToken, User

__all__ = [
    "Agent",
    "AgentLink",
    "AgentRun",
    "AgentTool",
    "Citation",
    "Connector",
    "Conversation",
    "Message",
    "RefreshToken",
    "Tool",
    "User",
]
