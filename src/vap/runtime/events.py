"""Server events of the turn pipeline and the call transport; binary audio travels as raw `bytes`."""

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import ConfigDict

from vap.schemas.base import StrictModel


class Ready(StrictModel):
    type: Literal["ready"] = "ready"
    conversation_id: UUID
    output_sample_rate: int
    max_call_s: int


class SpeechStart(StrictModel):
    type: Literal["speech.start"] = "speech.start"


class SpeechEnd(StrictModel):
    type: Literal["speech.end"] = "speech.end"


class TranscriptPartial(StrictModel):
    type: Literal["transcript.partial"] = "transcript.partial"
    utterance_id: int
    text: str


class TranscriptFinal(StrictModel):
    type: Literal["transcript.final"] = "transcript.final"
    utterance_id: int
    text: str
    language: str | None


class AgentTextDelta(StrictModel):
    model_config = ConfigDict(str_strip_whitespace=False)  # a delta may start with the space between words

    type: Literal["agent.text.delta"] = "agent.text.delta"
    turn_id: UUID
    agent_id: UUID
    text: str


class AgentRef(StrictModel):
    id: UUID
    name: str


class HandoffEv(StrictModel):
    type: Literal["handoff"] = "handoff"
    turn_id: UUID
    from_agent: AgentRef
    to_agent: AgentRef
    announcement: str


class AudioStart(StrictModel):
    type: Literal["audio.start"] = "audio.start"
    turn_id: UUID
    agent_id: UUID


class AudioStop(StrictModel):
    type: Literal["audio.stop"] = "audio.stop"
    turn_id: UUID
    reason: Literal["done", "barge_in"]


class UsageItem(StrictModel):
    stage: str
    model_id: str
    units: dict[str, int]
    cost_inr: Decimal | None
    estimated: bool


class TurnLatency(StrictModel):
    eos_ms: int | None = None
    stt_ms: int | None = None
    llm_ttft_ms: int | None = None
    tts_ttfb_ms: int | None = None
    gap_ms: int | None = None
    greet_ms: int | None = None


class TurnDone(StrictModel):
    type: Literal["turn.done"] = "turn.done"
    turn_id: UUID
    usage: list[UsageItem]
    cost_inr: Decimal | None
    latency: TurnLatency
    interrupted: bool


class AuthExpiring(StrictModel):
    type: Literal["auth.expiring"] = "auth.expiring"
    expires_in_s: int


class ErrorEv(StrictModel):
    type: Literal["error"] = "error"
    code: Literal[
        "unsupported", "bad_message", "stt_unavailable", "llm_failed", "tts_failed", "limit_reached",
        "internal", "auth_failed",
    ]
    message: str


class CallEnded(StrictModel):
    type: Literal["call.ended"] = "call.ended"
    reason: Literal["client_end", "max_duration", "idle", "auth_expired", "server_error"]


ServerEvent = (
    Ready | SpeechStart | SpeechEnd | TranscriptPartial | TranscriptFinal | AgentTextDelta | HandoffEv
    | AudioStart | AudioStop | TurnDone | AuthExpiring | ErrorEv | CallEnded
)  # fmt: skip
