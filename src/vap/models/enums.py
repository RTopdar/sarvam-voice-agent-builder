from enum import StrEnum


class ConnectorType(StrEnum):
    http = "http"
    mcp = "mcp"
    databricks = "databricks"


class ConnectorStatus(StrEnum):
    active = "active"
    error = "error"
    disabled = "disabled"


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


class TemplateKind(StrEnum):
    instructions = "instructions"
    tone = "tone"


class PriceUnit(StrEnum):
    token_in = "token_in"  # noqa: S105
    token_cached = "token_cached"  # noqa: S105
    token_out = "token_out"  # noqa: S105
    stt_second = "stt_second"
    tts_char = "tts_char"
