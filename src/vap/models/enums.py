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


class Stage(StrEnum):
    llm = "llm"
    stt = "stt"
    tts = "tts"
    eos = "eos"  # end-of-speech detection delay
    e2e = "e2e"  # response gap: caller stops speaking -> first audio byte
    greet = "greet"  # greeting turn: session start -> first greeting audio byte


class SampleSource(StrEnum):
    probe = "probe"
    live = "live"


class TurnKind(StrEnum):
    greeting = "greeting"
    caller = "caller"
