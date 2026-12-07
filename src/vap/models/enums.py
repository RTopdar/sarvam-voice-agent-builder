"""Fixed sets of values used by the models, schemas and services. Stored as text in the database."""

from enum import StrEnum


class ConnectorType(StrEnum):
    """Where a connector's tools come from: HTTP, MCP or Databricks."""
    http = "http"
    mcp = "mcp"
    databricks = "databricks"


class ConnectorStatus(StrEnum):
    """Health of a connector."""
    active = "active"
    error = "error"
    disabled = "disabled"


class MessageRole(StrEnum):
    """Who a stored message is from: the caller, an agent, a tool or the system."""
    user = "user"
    assistant = "assistant"
    tool = "tool"
    system = "system"


class Channel(StrEnum):
    """How the caller reached the app."""
    voice = "voice"
    text = "text"


class RunStatus(StrEnum):
    """Outcome of one agent turn."""
    running = "running"
    succeeded = "succeeded"
    failed = "failed"


class TemplateKind(StrEnum):
    """Whether a prompt template holds instructions or tone text."""
    instructions = "instructions"
    tone = "tone"


class PriceUnit(StrEnum):
    """What a price row charges for: a token (input, cached or output), a second of speech or a character."""
    token_in = "token_in"  # noqa: S105
    token_cached = "token_cached"  # noqa: S105
    token_out = "token_out"  # noqa: S105
    stt_second = "stt_second"
    tts_char = "tts_char"


class Stage(StrEnum):
    """A measured step of a call. stt, llm and tts are billed; eos, e2e and greet are timing only."""
    llm = "llm"
    stt = "stt"
    tts = "tts"
    eos = "eos"  # end-of-speech detection delay
    e2e = "e2e"  # response gap: caller stops speaking -> first audio byte
    greet = "greet"  # greeting turn: session start -> first greeting audio byte


class SampleSource(StrEnum):
    """Where a latency sample came from: an admin-run probe or a live call."""
    probe = "probe"
    live = "live"


class TurnKind(StrEnum):
    """Whether a turn is the agent's opening greeting or a reply to something the caller said."""
    greeting = "greeting"
    caller = "caller"
