"""Import every table so SQLModel.metadata is complete (Alembic autogenerate relies on it)."""

from vap.models.agent import Agent, AgentTool, PromptTemplate
from vap.models.app import App
from vap.models.citation import Citation
from vap.models.connector import Connector, Tool
from vap.models.conversation import AgentRun, Conversation, Message
from vap.models.latency import LatencySample
from vap.models.ledger import HandoffEvent, ToolCall, UsageEvent
from vap.models.price import Price
from vap.models.user import RefreshToken, User

__all__ = [
    "Agent",
    "AgentRun",
    "App",
    "AgentTool",
    "Citation",
    "Connector",
    "Conversation",
    "HandoffEvent",
    "LatencySample",
    "Message",
    "Price",
    "PromptTemplate",
    "RefreshToken",
    "Tool",
    "ToolCall",
    "UsageEvent",
    "User",
]
