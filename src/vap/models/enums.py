from enum import StrEnum


class LinkType(StrEnum):
    delegate = "delegate"
    handoff = "handoff"


class ConnectorType(StrEnum):
    http = "http"
    mcp = "mcp"
    databricks = "databricks"


class ConnectorStatus(StrEnum):
    active = "active"
    error = "error"
    disabled = "disabled"


class CitationMode(StrEnum):
    required = "required"
    optional = "optional"
    off = "off"


class MessageRole(StrEnum):
    user = "user"
    assistant = "assistant"
    tool = "tool"
    system = "system"


class Channel(StrEnum):
    voice = "voice"
    text = "text"


class RunStatus(StrEnum):
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
