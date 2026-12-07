"""One caller turn, from the final transcript to spoken audio: LLM -> sentences -> TTS -> speaker.

Where it sits: the VAD and STT (audio_in) hand a final transcript to call_session, which starts
`run_turn` here. Each turn runs the LLM for the active agent, cuts its text into sentences, sends
each sentence to TTS and yields the audio as raw bytes. The WebSocket route is only an adapter.

Order: AudioStart, deltas interleaved with audio, [HandoffEv, announcement audio in the outgoing voice,
incoming agent run], AudioStop, TurnDone. Cancelling the consumer (barge-in) persists what was
heard and settles the ledger with an estimate for the LLM call that never got its usage chunk.
"""

import asyncio
import contextlib
import time
from collections.abc import AsyncGenerator, AsyncIterator, Callable, Coroutine
from contextlib import aclosing
from dataclasses import dataclass, field
from typing import Any, NamedTuple, cast
from uuid import UUID

import structlog
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from vap.core.config import Settings
from vap.core.constants import APOLOGY_TEXT, FALLBACK_TEXT
from vap.models import Agent, AgentRun
from vap.runtime.events import (
    AgentRef,
    AgentTextDelta,
    AudioStart,
    AudioStop,
    ErrorEv,
    HandoffEv,
    ServerEvent,
    TurnDone,
)
from vap.runtime.handoff import allowed_targets, tools_for_turn
from vap.runtime.llm_turn import ContentDelta, HandoffRequested, LlmEvent, build_agent, stream_llm_turn
from vap.runtime.tools import ToolCtx
from vap.runtime.tracing import CallTracer, TurnSpan
from vap.runtime.turn_store import (
    CallState,
    HandoffRecord,
    Segment,
    TurnInput,
    TurnResult,
    close_turn,
    load_turn_context,
    open_turn,
    turn_latency,
    usage_items,
)
from vap.services.ledger_service import sum_cost
from vap.services.prompt_service import count_tokens
from vap.services.runtime_prompt import GREETING_CUE, HandoffBriefing, build_system_prompt, history_messages
from vap.voice.chunker import SentenceChunker
from vap.voice.protocols import TtsAudio, TtsFactory, TtsFailed, TtsSession, tts_config_for
from vap.voice.stubs import ChatModelFactory

__all__ = ["CallState", "TurnDeps", "TurnInput", "run_turn"]

log = structlog.get_logger()
MS = 1000
Out = AsyncGenerator[ServerEvent | bytes, None]
BRIEFING_LINES = 2  # recent caller lines the incoming agent sees


@dataclass
class TurnDeps:
    """Everything a turn needs from outside, passed in so tests and live checks can swap providers."""

    session_factory: async_sessionmaker[AsyncSession]
    settings: Settings
    chat_factory: ChatModelFactory
    tts_factory: TtsFactory
    tracer: CallTracer
    clock: Callable[[], float] = time.monotonic


@dataclass
class _Audio:
    """One TTS audio chunk, tagged with the sentence it belongs to."""

    index: int  # sentence number within the segment
    pcm: bytes


@dataclass
class _Flow:
    """Progress of one `speak()` run. It ends when the LLM is done and TTS has finished every sentence."""

    sent: int = 0  # sentences handed to TTS
    done: int = 0  # sentences TTS finished
    llm_over: bool = False
    ended: bool = False
    tts_dead: bool = False


async def _lines(text: str) -> AsyncIterator[LlmEvent]:
    """A scripted line (handoff announcement or apology) shaped like an LLM stream, so no model is called."""
    yield ContentDelta(text)


@dataclass
class _Turn:
    """State of one turn while it runs: the open run row, the TTS session and the segments spoken so far."""

    deps: TurnDeps
    state: CallState
    inp: TurnInput
    turn_id: UUID
    tts: TtsSession
    span: TurnSpan
    result: TurnResult
    roster: list[Agent]
    history: list[BaseMessage]
    calls_used: int = 0
    first_audio_at: float | None = field(default=None, init=False)

    def _first_audio(self) -> None:
        """Record the response gap (caller's end of speech to first audio) and, on the greeting, greet_ms."""
        if self.first_audio_at is not None:
            return
        now = self.first_audio_at = self.deps.clock()
        if self.inp.speech_end_at is not None:
            self.result.gap_ms = max(int((now - self.inp.speech_end_at) * MS), 0)
        if self.inp.text is None and self.state.session_start_at is not None:
            self.result.greet_ms = max(int((now - self.state.session_start_at) * MS), 0)

    async def speak(
        self, seg: Segment, source: AsyncIterator[LlmEvent], emit_text: bool
    ) -> Out:
        """Run `source` into the chunker and TTS; yield deltas and audio in arrival order."""
        clock, tts = self.deps.clock, self.tts
        out: asyncio.Queue[ServerEvent | _Audio | None] = asyncio.Queue()
        chunker, flow = SentenceChunker(), _Flow()

        def finish() -> None:
            if not flow.ended and flow.llm_over and (flow.done >= flow.sent or flow.tts_dead):
                flow.ended = True
                out.put_nowait(None)

        def tts_failed() -> None:
            if not flow.tts_dead:
                flow.tts_dead = True
                log.warning("turn.tts_failed", turn_id=str(self.turn_id))
                out.put_nowait(ErrorEv(code="tts_failed", message="Speech synthesis failed"))
            finish()

        async def say(text: str) -> None:
            if flow.tts_dead:
                return
            seg.first_speak_at = seg.first_speak_at or clock()
            seg.sentences.append(text)
            seg.spoken.append(False)
            flow.sent += 1
            seg.tts_chars += len(text)
            try:
                await tts.speak(text)
            except Exception:  # noqa: BLE001  # one dead voice must not end the turn
                tts_failed()

        async def pump_llm() -> None:
            try:
                async for ev in source:
                    if isinstance(ev, ContentDelta):
                        seg.text += ev.text
                        if emit_text:
                            delta = AgentTextDelta(turn_id=self.turn_id, agent_id=seg.agent.id, text=ev.text)
                            out.put_nowait(delta)
                        for sentence in chunker.push(ev.text):
                            await say(sentence)
                    elif isinstance(ev, HandoffRequested):
                        seg.handoff = ev
                    else:
                        seg.done = ev
                for sentence in chunker.flush():
                    await say(sentence)
                if seg.llm_called and not seg.text.strip() and seg.handoff is None:
                    cut = seg.done is not None and seg.done.empty_due_to_length
                    log.warning("turn.empty_answer", turn_id=str(self.turn_id), length_cut=cut)
                    await say(FALLBACK_TEXT if cut else APOLOGY_TEXT)
            except Exception as exc:  # noqa: BLE001
                # the call died before its usage chunk: nothing to bill, the apology is a scripted line
                seg.llm_called = False
                log.warning("turn.llm_failed", turn_id=str(self.turn_id), error=type(exc).__name__)
                out.put_nowait(ErrorEv(code="llm_failed", message="The agent could not answer"))
                await say(APOLOGY_TEXT)
            flow.llm_over = True
            finish()

        async def pump_tts() -> None:
            index = 0
            try:
                async for ev in tts.audio():
                    if isinstance(ev, TtsAudio):
                        if seg.tts_ttfb_ms is None and seg.first_speak_at is not None:
                            seg.tts_ttfb_ms = int((clock() - seg.first_speak_at) * MS)
                        out.put_nowait(_Audio(index, ev.pcm))
                    elif isinstance(ev, TtsFailed):
                        tts_failed()
                    else:
                        index, flow.done = index + 1, flow.done + 1
                        finish()
            except Exception as exc:  # noqa: BLE001
                log.warning("turn.tts_stream_error", error=type(exc).__name__)
            if not flow.ended:  # the audio stream closed before every sentence was voiced
                tts_failed()

        tasks = [asyncio.create_task(pump_llm()), asyncio.create_task(pump_tts())]
        try:
            while (item := await out.get()) is not None:
                if not isinstance(item, _Audio):
                    yield item
                    continue
                if item.index < len(seg.spoken):
                    seg.spoken[item.index] = True
                self._first_audio()
                yield item.pcm
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def agent_pass(
        self, agent: Agent, briefing: HandoffBriefing | None, *, may_hand_off: bool
    ) -> Out:
        """One LLM pass for one agent: build its prompt and tools, speak the reply, bill the usage.

        `may_hand_off` is False for the incoming agent of a transfer: a second hop in the same turn
        is refused by not offering the transfer tool at all.
        """
        deps, state = self.deps, self.state
        parts = build_system_prompt(state.app, agent, state.caller, briefing, self.roster)
        user_text = self.inp.text if self.inp.text is not None else GREETING_CUE
        messages = [SystemMessage(parts.text), *self.history, HumanMessage(user_text)]
        seg = Segment(agent, prompt_tokens=sum(count_tokens(str(m.content)) for m in messages))
        self.result.segments.append(seg)
        ctx = ToolCtx(
            conversation_id=state.conversation_id, run_id=self.turn_id, agent_id=agent.id,
            session_factory=deps.session_factory, conversation_calls_used=self.calls_used,
            handoff_count=state.handoff_count, handoff_cap=deps.settings.max_handoffs_per_conversation,
            from_slug=agent.slug,
        )  # fmt: skip
        tools = tools_for_turn(agent, self.roster, handoff_allowed=may_hand_off, extra=[], ctx=ctx)
        graph = build_agent(deps.chat_factory(agent), tools, deps.settings, self.calls_used)
        stream = cast(AsyncGenerator[LlmEvent, None], stream_llm_turn(graph, messages, deps.clock))
        async with aclosing(stream) as source:
            async with aclosing(self.speak(seg, source, emit_text=True)) as heard:
                async for item in heard:
                    yield item
        if seg.done:
            usage = {"input": seg.done.units.input_tokens, "output": seg.done.units.output_tokens}
            prompt = {"caller": self.inp.text, "history_messages": len(self.history)}
            self.span.generation(agent.slug, agent.model_name, prompt, seg.text, usage)

    async def hand_off(self, agent: Agent, first: Segment) -> Out:
        """Carry out a transfer requested in `first`: announce it in the outgoing voice, then run the target.

        An unknown target is not fatal: the caller hears an apology and the outgoing agent keeps the call.
        """
        request = first.handoff
        target = allowed_targets(agent, self.roster).get(request.target) if request else None
        if request is None:
            return
        if target is None:
            log.warning("handoff.unknown_target", turn_id=str(self.turn_id))
            apology = Segment(agent, llm_called=False)
            self.result.segments.append(apology)
            async with aclosing(self.speak(apology, _lines(APOLOGY_TEXT), emit_text=False)) as heard:
                async for item in heard:
                    yield item
            return
        state, result = self.state, self.result
        yield HandoffEv(
            turn_id=self.turn_id, from_agent=AgentRef(id=agent.id, name=agent.name),
            to_agent=AgentRef(id=target.id, name=target.name), announcement=request.announcement,
        )  # fmt: skip
        line = Segment(agent, llm_called=False)  # the outgoing agent's voice says the announcement
        result.segments.append(line)
        async with aclosing(self.speak(line, _lines(request.announcement), emit_text=False)) as heard:
            async for item in heard:
                yield item
        record = HandoffRecord(agent.id, target.id, request.issue_summary, request.announcement)
        result.handoffs.append(record)
        state.active_agent_id, state.handoff_count = target.id, state.handoff_count + 1
        result.active_agent_id, result.handoff_count = target.id, state.handoff_count
        self.span.event("handoff", {"from": agent.slug, "to": target.slug})
        language, rate = state.caller.language, self.deps.settings.tts_sample_rate
        await self.tts.reconfigure(tts_config_for(target, language, rate))  # D-TTS-3: new voice, new socket
        said = [m.content for m in self.history if isinstance(m, HumanMessage)]
        said = [str(c) for c in said] + ([self.inp.text] if self.inp.text else [])
        # the incoming agent gets the issue and the caller's last lines, not the whole history
        briefing = HandoffBriefing(agent.name, request.issue_summary, said[-BRIEFING_LINES:])
        async with aclosing(self.agent_pass(target, briefing, may_hand_off=False)) as incoming:
            async for item in incoming:
                yield item
        # the transfer counts as confirmed when the new agent's reply contains a question
        record.confirmed = "?" in result.segments[-1].text
        if not record.confirmed:
            log.warning("handoff.unconfirmed", turn_id=str(self.turn_id), to_agent=target.slug)


async def run_turn(deps: TurnDeps, state: CallState, inp: TurnInput) -> Out:
    """Run one turn end to end and yield its events and audio; always ends with TurnDone (or ErrorEv).

    The turn row is opened first and closed in `finally`, so every turn is persisted, cut off or not.
    """
    settings, clock = deps.settings, deps.clock
    started = clock()
    result = TurnResult(inp)
    # kept in its own task: a barge-in that cancels this generator must not lose the caller's line
    opening = asyncio.ensure_future(_open(deps, state, inp))
    try:
        opened = await asyncio.shield(opening)
    except asyncio.CancelledError:
        # wait for the row, then close it as interrupted
        with contextlib.suppress(Exception):
            if opened := await opening:
                result.interrupted = True
                await asyncio.shield(_persist(deps, opened.turn, result))
        raise
    if opened is None:
        yield ErrorEv(code="internal", message="This app has no active agent")
        return
    turn, agent, roster = opened.turn, opened.agent, opened.roster
    history, calls_used = opened.history, opened.calls_used
    tts: TtsSession | None = None
    completed = False
    try:
        tts = await deps.tts_factory(tts_config_for(agent, state.caller.language, settings.tts_sample_rate))
        with deps.tracer.turn(turn.id, agent.name) as span:
            result.trace_id = span.trace_id
            run = _Turn(deps, state, inp, turn.id, tts, span, result, roster, history, calls_used)
            yield AudioStart(turn_id=turn.id, agent_id=agent.id)
            try:
                # handoff guard: at the per-call cap the transfer tool is not offered this turn
                may_hand_off = state.handoff_count < settings.max_handoffs_per_conversation
                async with aclosing(run.agent_pass(agent, None, may_hand_off=may_hand_off)) as first:
                    async for item in first:
                        yield item
                async with aclosing(run.hand_off(agent, result.segments[0])) as handoff:
                    async for item in handoff:
                        yield item
            except Exception as exc:  # noqa: BLE001
                result.error = type(exc).__name__
                log.error("turn.failed", turn_id=str(turn.id), error=result.error)
                yield ErrorEv(code="internal", message="The turn failed")
            completed = True
            yield AudioStop(turn_id=turn.id, reason="done")
    finally:
        result.interrupted = not completed
        result.total_ms = int((clock() - started) * MS)
        events = await _unstoppable(_wrap_up(deps, tts, turn, result))
    log.info("turn.done", turn_id=str(turn.id), gap_ms=result.gap_ms, segments=len(result.segments))
    yield TurnDone(
        turn_id=turn.id, usage=usage_items(events), cost_inr=sum_cost(events),
        latency=turn_latency(result), interrupted=False,
    )  # fmt: skip


async def _unstoppable[T](work: Coroutine[Any, Any, T]) -> T:
    """A barge-in must not lose a turn mid-save: finish the work, then let the cancel through."""
    task = asyncio.ensure_future(work)
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await asyncio.shield(task)
        raise


async def _wrap_up(deps: TurnDeps, tts: TtsSession | None, turn, result: TurnResult):  # noqa: ANN001, ANN202
    """Close the TTS socket and write the turn to the database; returns the usage events for TurnDone."""
    if tts is not None:
        with contextlib.suppress(Exception):
            await tts.close()
    try:
        return await _persist(deps, turn, result)
    except Exception as exc:  # noqa: BLE001  # the caller still gets TurnDone; the ledger gap is logged
        log.error("turn.persist_failed", turn_id=str(turn.id), error=type(exc).__name__)
        return []


class _Opened(NamedTuple):
    turn: AgentRun
    agent: Agent
    roster: list[Agent]
    history: list[BaseMessage]
    calls_used: int


async def _open(deps: TurnDeps, state: CallState, inp: TurnInput) -> _Opened | None:
    """Read the turn's context, then open its row with the caller's line. None: no agent can answer."""
    async with deps.session_factory() as db:
        roster, messages, calls_used = await load_turn_context(db, state)
    agent = next((a for a in roster if a.id == state.active_agent_id), None) or next(
        (a for a in roster if a.is_orchestrator), None
    )
    if agent is None:
        return None
    state.active_agent_id = agent.id
    history = history_messages(messages, state.app.history_window)
    async with deps.session_factory() as db:
        turn = await open_turn(db, state, inp)
    if inp.on_open:
        inp.on_open(turn.id)
    return _Opened(turn, agent, roster, history, calls_used)


async def _persist(deps: TurnDeps, turn, result: TurnResult):  # noqa: ANN001, ANN202
    """Write the turn's messages, handoffs, usage and latency in one session."""
    async with deps.session_factory() as db:
        return await close_turn(db, deps.settings, turn, result)
