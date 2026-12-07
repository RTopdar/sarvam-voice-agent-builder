"""Server events of the turn pipeline and the call transport; binary audio travels as raw `bytes`."""

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import ConfigDict

from vap.schemas.base import StrictModel


class Ready(StrictModel):
    """First message of a call: the client may start sending audio. Output is PCM at `output_sample_rate`."""

    type: Literal["ready"] = "ready"
    conversation_id: UUID
    output_sample_rate: int
    max_call_s: int


class SpeechStart(StrictModel):
    """The VAD heard the caller start speaking."""

    type: Literal["speech.start"] = "speech.start"


class SpeechEnd(StrictModel):
    """The VAD decided the caller stopped (after the hangover silence)."""

    type: Literal["speech.end"] = "speech.end"


class TranscriptPartial(StrictModel):
    """Live caption: the whole line so far for this utterance; replace the previous one, do not append."""

    type: Literal["transcript.partial"] = "transcript.partial"
    utterance_id: int
    text: str


class TranscriptFinal(StrictModel):
    """The STT's final text for one utterance; it starts a turn."""

    type: Literal["transcript.final"] = "transcript.final"
    utterance_id: int
    text: str
    language: str | None


class AgentTextDelta(StrictModel):
    """One piece of the agent's reply text, as it is generated (shown in the UI, spoken separately)."""

    model_config = ConfigDict(str_strip_whitespace=False)  # a delta may start with the space between words

    type: Literal["agent.text.delta"] = "agent.text.delta"
    turn_id: UUID
    agent_id: UUID
    text: str


class AgentRef(StrictModel):
    """Id and display name of an agent, as shown in a handoff."""

    id: UUID
    name: str


class HandoffEv(StrictModel):
    """The caller is being transferred; the announcement is spoken in the outgoing agent's voice first."""

    type: Literal["handoff"] = "handoff"
    turn_id: UUID
    from_agent: AgentRef
    to_agent: AgentRef
    announcement: str


class AudioStart(StrictModel):
    """Audio for a turn is about to follow as binary frames."""

    type: Literal["audio.start"] = "audio.start"
    turn_id: UUID
    agent_id: UUID


class AudioStop(StrictModel):
    """Audio for a turn has ended: `done` when it finished, `barge_in` when the caller cut it off."""

    type: Literal["audio.stop"] = "audio.stop"
    turn_id: UUID
    reason: Literal["done", "barge_in"]


class UsageItem(StrictModel):
    """One billed line of a turn: a stage (stt, llm, tts), its units and cost; `estimated` marks a guess."""

    stage: str
    model_id: str
    units: dict[str, int]
    cost_inr: Decimal | None
    estimated: bool


class TurnLatency(StrictModel):
    """Timings of one turn in ms; None when that stage did not run.

    eos_ms is the VAD silence wait (the hangover) before end of speech, not STT time.
    stt_ms is the wait for the STT final after that. gap_ms is caller end of speech to first audio.
    greet_ms is session start to first greeting audio, set only on the greeting turn.
    """

    eos_ms: int | None = None
    stt_ms: int | None = None
    llm_ttft_ms: int | None = None
    tts_ttfb_ms: int | None = None
    gap_ms: int | None = None
    greet_ms: int | None = None


class TurnDone(StrictModel):
    """Last event of a turn: usage, cost and latency. Always sent with interrupted=False; a cut-off turn
    is reported by AudioStop(reason="barge_in") instead."""

    type: Literal["turn.done"] = "turn.done"
    turn_id: UUID
    usage: list[UsageItem]
    cost_inr: Decimal | None
    latency: TurnLatency
    interrupted: bool


class AuthExpiring(StrictModel):
    """Warns the client that its login will expire soon."""

    type: Literal["auth.expiring"] = "auth.expiring"
    expires_in_s: int


class ErrorEv(StrictModel):
    """A failure the caller can be told about. `message` is fixed text from our code, not provider output."""

    type: Literal["error"] = "error"
    code: Literal[
        "unsupported", "bad_message", "stt_unavailable", "llm_failed", "tts_failed", "limit_reached",
        "internal", "auth_failed",
    ]
    message: str


class CallEnded(StrictModel):
    """Final message of a call, with the reason it ended."""

    type: Literal["call.ended"] = "call.ended"
    reason: Literal["client_end", "max_duration", "idle", "auth_expired", "server_error"]


# every JSON message the server can send on the call socket; binary audio is not in this union
ServerEvent = (
    Ready | SpeechStart | SpeechEnd | TranscriptPartial | TranscriptFinal | AgentTextDelta | HandoffEv
    | AudioStart | AudioStop | TurnDone | AuthExpiring | ErrorEv | CallEnded
)  # fmt: skip
