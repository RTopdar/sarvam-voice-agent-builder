"""Turn persistence: caller message and turn row on open; messages, handoffs, ledger, latency on close."""

from collections.abc import Callable
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from vap.core.config import Settings
from vap.core.constants import STT_MODEL, VAD_MODEL_ID
from vap.core.retry import db_retry
from vap.models import Agent, AgentRun, App, Conversation, HandoffEvent, Message, UsageEvent
from vap.models.enums import MessageRole, RunStatus, SampleSource, Stage, TurnKind
from vap.repositories.agents import list_agents
from vap.repositories.conversations import (
    caller_turns_before,
    count_tool_calls,
    next_turn_index,
    recent_messages,
)
from vap.runtime.events import TurnLatency, UsageItem
from vap.runtime.llm_turn import HandoffRequested, LlmDone, partial_units
from vap.schemas.latency import LatencySampleCreate
from vap.services.latency_service import record_sample
from vap.services.ledger_service import Units, UsageRecord, record_usage
from vap.services.runtime_prompt import CallerContext


@dataclass
class CallState:
    """What a call knows between turns: the conversation, the active agent and the caller."""

    conversation_id: UUID
    user_id: UUID
    app: App
    active_agent_id: UUID
    caller: CallerContext
    handoff_count: int
    session_start_at: float | None = None  # pipeline clock; the greeting gap starts here, None = unknown


@dataclass
class TurnInput:
    """What starts a turn: the caller's final text (or the greeting) and the timings measured before it."""

    text: str | None  # None is the greeting: it runs on GREETING_CUE, which is never stored
    kind: TurnKind
    utterance_id: int | None
    speech_end_at: float | None  # pipeline clock: when the response gap starts
    eos_ms: int | None  # last voiced frame -> server declares end of speech (VAD hangover)
    stt_ms: int | None  # wait for the STT final after that
    stt_audio_ms: int  # audio forwarded to STT, which is what Sarvam bills (D-STT-4)
    on_open: Callable[[UUID], None] | None = None  # called once the turn row exists


@dataclass
class Segment:
    """One agent's speech in a turn: an LLM pass, or a scripted line (`llm_called` False)."""

    agent: Agent
    llm_called: bool = True
    text: str = ""
    sentences: list[str] = field(default_factory=list)  # sent to TTS
    spoken: list[bool] = field(default_factory=list)  # first audio chunk of the sentence was yielded
    tts_chars: int = 0
    tts_ttfb_ms: int | None = None
    first_speak_at: float | None = None
    prompt_tokens: int = 0
    done: LlmDone | None = None
    handoff: HandoffRequested | None = None

    @property
    def spoken_text(self) -> str:
        return " ".join(s for s, heard in zip(self.sentences, self.spoken, strict=True) if heard)


@dataclass
class HandoffRecord:
    """One transfer made during a turn, saved as a HandoffEvent."""

    from_agent_id: UUID
    to_agent_id: UUID
    issue_summary: str
    announcement: str
    confirmed: bool = False


@dataclass
class TurnResult:
    """Everything a finished or cut-off turn produced, collected by the pipeline, saved by `close_turn`."""

    inp: TurnInput
    segments: list[Segment] = field(default_factory=list)
    handoffs: list[HandoffRecord] = field(default_factory=list)
    interrupted: bool = False
    error: str | None = None
    gap_ms: int | None = None
    greet_ms: int | None = None
    total_ms: int = 0
    trace_id: str | None = None
    active_agent_id: UUID | None = None
    handoff_count: int = 0


@db_retry
async def load_turn_context(
    session: AsyncSession, state: CallState
) -> tuple[list[Agent], list[Message], int]:
    """Everything a turn reads before it starts: active agents, recent messages, tool calls used."""
    roster = await list_agents(session, state.app.id, include_inactive=False)
    messages = await recent_messages(session, state.conversation_id, state.app.history_window * 2)
    return list(roster), list(messages), await count_tool_calls(session, state.conversation_id)


async def open_turn(session: AsyncSession, state: CallState, inp: TurnInput) -> AgentRun:
    """Create the turn row and, for a caller turn, its user message, committed before the model runs."""
    turn = AgentRun(
        conversation_id=state.conversation_id,
        agent_id=state.active_agent_id,
        index=await next_turn_index(session, state.conversation_id),
        kind=inp.kind,
    )
    session.add(turn)
    await session.flush()
    if inp.text is not None:
        session.add(Message(
            conversation_id=state.conversation_id, run_id=turn.id, role=MessageRole.user, content=inp.text
        ))  # fmt: skip
    await session.commit()
    return turn


async def record_stt_remainder(
    session: AsyncSession, settings: Settings, run_id: UUID, audio_ms: int, *, estimated: bool
) -> None:
    """Bill STT audio that was sent after the last final to the turn it was spoken in."""
    if (turn := await session.get(AgentRun, run_id)) is None:
        return
    units = Units(audio_ms=audio_ms)
    rec = UsageRecord(turn.conversation_id, run_id, turn.agent_id, Stage.stt, STT_MODEL, units, estimated)
    await record_usage(session, settings, rec)
    await session.commit()


def _llm_units(seg: Segment) -> tuple[Units, bool]:
    if seg.done:
        return seg.done.units, seg.done.estimated
    return partial_units(seg.text, seg.prompt_tokens), True  # cancelled stream: no usage chunk arrived


def _usage_records(turn: AgentRun, result: TurnResult) -> list[UsageRecord]:
    """One usage record per billed stage: STT audio, each agent's LLM pass, and each TTS text."""

    def rec(stage: Stage, model: str, units: Units, agent_id: UUID | None, estimated: bool) -> UsageRecord:
        return UsageRecord(turn.conversation_id, turn.id, agent_id, stage, model, units, estimated)

    inp = result.inp
    out = []
    if inp.kind is TurnKind.caller and inp.stt_audio_ms > 0:
        stt = rec(Stage.stt, STT_MODEL, Units(audio_ms=inp.stt_audio_ms), turn.agent_id, True)
        out.append(stt)
        stt.latency_ms = inp.stt_ms
    for seg in result.segments:
        if seg.llm_called:
            units, estimated = _llm_units(seg)
            llm = rec(Stage.llm, seg.agent.model_name, units, seg.agent.id, estimated)
            llm.latency_ms, llm.ttft_ms = (seg.done.total_ms, seg.done.ttft_ms) if seg.done else (None, None)
            out.append(llm)
        if seg.tts_chars:
            tts = rec(Stage.tts, seg.agent.voice["model"], Units(chars=seg.tts_chars), seg.agent.id, False)
            tts.ttft_ms = seg.tts_ttfb_ms
            out.append(tts)
    return out


def turn_latency(result: TurnResult) -> TurnLatency:
    """Latency figures of a turn, taken from the first LLM pass and the first TTS audio that exists."""
    llm = next((s.done for s in result.segments if s.done), None)
    return TurnLatency(
        eos_ms=result.inp.eos_ms,
        stt_ms=result.inp.stt_ms,
        llm_ttft_ms=llm.ttft_ms if llm else None,
        tts_ttfb_ms=next((s.tts_ttfb_ms for s in result.segments if s.tts_ttfb_ms is not None), None),
        gap_ms=result.gap_ms,
        greet_ms=result.greet_ms,
    )


def usage_items(events: list[UsageEvent]) -> list[UsageItem]:
    """The TurnDone view of the ledger: only the non-zero units of each event."""
    fields =("input_tokens", "cached_tokens", "output_tokens", "reasoning_tokens", "audio_ms", "chars")
    return [
        UsageItem(
            stage=e.stage.value, model_id=e.model_id, estimated=e.estimated, cost_inr=e.cost_inr,
            units={f: v for f in fields if (v := getattr(e, f))},
        )  # fmt: skip
        for e in events
    ]


def _samples(conversation_id: UUID, result: TurnResult, first_turn: bool) -> list[LatencySampleCreate]:
    lat, first = turn_latency(result), result.segments[0] if result.segments else None
    live = SampleSource.live

    def sample(stage: Stage, model: str, total: int, ttft: int | None = None) -> LatencySampleCreate:
        return LatencySampleCreate(
            stage=stage, model_id=model, source=live, total_ms=total, ttft_ms=ttft,
            conversation_id=conversation_id,
        )  # fmt: skip

    out: list[LatencySampleCreate] = []
    if first is None:
        return out
    agent_model, voice_model = first.agent.model_name, first.agent.voice["model"]
    if result.inp.kind is TurnKind.caller:
        if lat.eos_ms is not None:  # the VAD silence wait, so it is filed under the VAD model
            out.append(sample(Stage.eos, VAD_MODEL_ID, lat.eos_ms))
        if lat.stt_ms is not None:
            out.append(sample(Stage.stt, STT_MODEL, lat.stt_ms))
        if lat.gap_ms is not None:
            e2e = sample(Stage.e2e, agent_model, lat.gap_ms)
            out.append(e2e.model_copy(update={"first_turn": first_turn}))
    if lat.greet_ms is not None:
        out.append(sample(Stage.greet, agent_model, lat.greet_ms))
    if llm := next((s.done for s in result.segments if s.done), None):
        out.append(sample(Stage.llm, agent_model, llm.total_ms, llm.ttft_ms))
    if lat.tts_ttfb_ms is not None:
        out.append(sample(Stage.tts, voice_model, lat.tts_ttfb_ms, lat.tts_ttfb_ms))
    return out


@db_retry  # one transaction: a retry redoes every row, so nothing may commit before the end
async def _save_turn(
    session: AsyncSession, settings: Settings, turn: AgentRun, result: TurnResult
) -> tuple[AgentRun, list[UsageEvent]]:
    turn = await session.get(AgentRun, turn.id) or turn  # the open_turn session is gone
    if turn.status is not RunStatus.running:  # the commit landed but its reply was lost: write nothing
        saved = await session.execute(select(UsageEvent).where(col(UsageEvent.run_id) == turn.id))
        return turn, list(saved.scalars().all())
    conversation_id = turn.conversation_id
    events = [await record_usage(session, settings, rec) for rec in _usage_records(turn, result)]
    last = result.segments[-1] if result.segments else None
    for seg in result.segments:
        # a turn that finished with nothing heard (dead TTS) still keeps its text for history
        if not (text := seg.spoken_text or ("" if result.interrupted else seg.text.strip())):
            continue
        units = _llm_units(seg)[0] if seg.llm_called else None
        session.add(Message(
            conversation_id=conversation_id, run_id=turn.id, agent_id=seg.agent.id,
            role=MessageRole.assistant, content=text, interrupted=result.interrupted and seg is last,
            input_tokens=units.input_tokens if units else None,
            output_tokens=units.output_tokens if units else None,
            reasoning_tokens=units.reasoning_tokens if units else None,
        ))  # fmt: skip
    for h in result.handoffs:
        session.add(HandoffEvent(
            conversation_id=conversation_id, run_id=turn.id, from_agent_id=h.from_agent_id,
            to_agent_id=h.to_agent_id, issue_summary=h.issue_summary, announcement=h.announcement,
            confirmed=h.confirmed,
        ))  # fmt: skip
    lat = turn_latency(result)
    llm_events = [e for e in events if e.stage is Stage.llm]
    turn.input_tokens = sum(e.input_tokens for e in llm_events)
    turn.output_tokens = sum(e.output_tokens for e in llm_events)
    turn.latency_ms, turn.interrupted = result.total_ms, result.interrupted
    turn.eos_ms, turn.stt_ms, turn.llm_ttft_ms = lat.eos_ms, lat.stt_ms, lat.llm_ttft_ms
    turn.tts_ttfb_ms, turn.gap_ms, turn.greet_ms = lat.tts_ttfb_ms, lat.gap_ms, lat.greet_ms
    turn.status = RunStatus.failed if result.error else RunStatus.succeeded
    turn.error, turn.langfuse_trace_id = result.error, result.trace_id
    if result.active_agent_id and (conv := await session.get(Conversation, conversation_id)):
        conv.active_agent_id, conv.handoff_count = result.active_agent_id, result.handoff_count
        session.add(conv)
    await session.commit()
    return turn, events


async def close_turn(
    session: AsyncSession, settings: Settings, turn: AgentRun, result: TurnResult
) -> list[UsageEvent]:
    """Save the turn, then record latency samples for completed turns only (a cut-off turn has no gap)."""
    turn, events = await _save_turn(session, settings, turn, result)
    conversation_id = turn.conversation_id
    if not result.interrupted:  # a cut-off turn has no meaningful response gap
        first_turn = await caller_turns_before(session, conversation_id, turn.index) == 0
        for sample in _samples(conversation_id, result, first_turn):
            await record_sample(session, sample)
    return events
