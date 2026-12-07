import asyncio
import contextlib
from decimal import Decimal

import structlog
from sqlmodel import col, select
from tests.fakes.chat import content, finish, reasoning, usage
from tests.fakes.pipeline import SpyChat, caller_input, greeting_input, make_rig

from vap.core.constants import APOLOGY_TEXT, FALLBACK_TEXT, STT_MODEL, VAD_MODEL_ID
from vap.models import AgentRun, LatencySample, Message, UsageEvent
from vap.models.enums import MessageRole, SampleSource, Stage, TurnKind
from vap.runtime.events import AgentTextDelta, AudioStart, AudioStop, ErrorEv, TurnDone

HELLO = [[content("Hello there."), content(" How can I help?"), usage(10, 8)]]


async def test_text_seam_turn_event_order(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    out = await rig.run(rig.state(), caller_input())
    kinds = [type(e).__name__ if not isinstance(e, bytes) else "bytes" for e in out]
    assert kinds[0] == "AudioStart" and kinds[-2:] == ["AudioStop", "TurnDone"]
    assert kinds.index("AgentTextDelta") < kinds.index("bytes")
    assert isinstance(out[0], AudioStart) and out[0].agent_id == rig.orch.id
    stop = out[-2]
    assert isinstance(stop, AudioStop) and stop.reason == "done"
    assert "".join(e.text for e in out if isinstance(e, AgentTextDelta)) == "Hello there. How can I help?"


async def test_reasoning_not_sent_to_tts(session_factory) -> None:
    rig = await make_rig(session_factory, [[reasoning("secret thought"), content("Hi."), usage(5, 20)]], HELLO)
    await rig.run(rig.state(), caller_input())
    assert [t for _, t in rig.tts_made[0].spoken] == ["Hi."]


async def test_tts_receives_sentences_under_500_chars(session_factory) -> None:
    long = [[content("word " * 300), usage(5, 300)]]
    rig = await make_rig(session_factory, long, HELLO)
    await rig.run(rig.state(), caller_input())
    spoken = [t for _, t in rig.tts_made[0].spoken]
    assert len(spoken) >= 3 and all(len(t) < 500 for t in spoken)


async def test_turn_done_cost_equals_sum_of_usage_events(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    out = await rig.run(rig.state(), caller_input(stt_audio_ms=2000))
    done = out[-1]
    assert isinstance(done, TurnDone)
    async with session_factory() as s:
        events = (await s.execute(select(UsageEvent))).scalars().all()
    assert {e.stage for e in events} == {Stage.stt, Stage.llm, Stage.tts}
    assert done.cost_inr is not None
    assert done.cost_inr == sum((e.cost_inr or Decimal(0) for e in events), Decimal(0))
    assert sum((u.cost_inr or Decimal(0) for u in done.usage), Decimal(0)) == done.cost_inr


async def test_stt_usage_uses_forwarded_audio_ms_and_is_estimated(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    await rig.run(rig.state(), caller_input(stt_audio_ms=3210))
    async with session_factory() as s:
        stt = (await s.execute(select(UsageEvent).where(col(UsageEvent.stage) == Stage.stt))).scalar_one()
    assert (stt.audio_ms, stt.estimated, stt.model_id) == (3210, True, STT_MODEL)


async def test_latency_samples_written_for_caller_turn(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    inp = caller_input(speech_end_at=rig.clock() - 0.5, eos_ms=700, stt_ms=150, stt_audio_ms=1000)
    out = await rig.run(rig.state(), inp)
    async with session_factory() as s:
        rows = (await s.execute(select(LatencySample))).scalars().all()
    by_stage = {r.stage: r for r in rows}
    assert set(by_stage) == {Stage.eos, Stage.stt, Stage.llm, Stage.tts, Stage.e2e}
    assert all(r.source == SampleSource.live for r in rows)
    assert by_stage[Stage.eos].model_id == VAD_MODEL_ID and by_stage[Stage.eos].total_ms == 700
    assert by_stage[Stage.e2e].model_id == rig.orch.model_name
    assert by_stage[Stage.e2e].total_ms >= 500
    done = out[-1]
    assert isinstance(done, TurnDone) and done.latency.gap_ms == by_stage[Stage.e2e].total_ms


async def test_greeting_writes_no_eos_or_e2e(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    await rig.run(rig.state(), greeting_input())
    async with session_factory() as s:
        stages = {r.stage for r in (await s.execute(select(LatencySample))).scalars().all()}
    assert not stages & {Stage.eos, Stage.stt, Stage.e2e}
    assert Stage.greet in stages


async def test_greeting_cue_not_stored_as_user_message(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    await rig.run(rig.state(), greeting_input())
    async with session_factory() as s:
        roles = [m.role for m in (await s.execute(select(Message))).scalars().all()]
        run = (await s.execute(select(AgentRun))).scalar_one()
    assert roles == [MessageRole.assistant]
    assert run.greet_ms is not None and run.gap_ms is None


async def test_llm_error_speaks_apology_and_emits_error(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    rig.chats["front"].fail = True
    out = await rig.run(rig.state(), caller_input())
    assert [e.code for e in out if isinstance(e, ErrorEv)] == ["llm_failed"]
    assert [t for _, t in rig.tts_made[0].spoken] == [APOLOGY_TEXT]
    assert isinstance(out[-1], TurnDone)


async def test_length_truncated_empty_answer_speaks_fallback(session_factory) -> None:
    rig = await make_rig(session_factory, [[finish("length"), usage(5, 5)]], HELLO)
    await rig.run(rig.state(), caller_input())
    assert [t for _, t in rig.tts_made[0].spoken] == [FALLBACK_TEXT]


async def test_langfuse_payload_has_no_caller_name(session_factory, monkeypatch) -> None:
    @contextlib.contextmanager
    def recording(**kwargs):
        rig.langfuse.log.append(kwargs)
        yield

    monkeypatch.setattr("vap.runtime.tracing.propagate_attributes", recording)
    script = [[content("Hello Asha, how can I help?"), usage(5, 8)]]
    rig = await make_rig(session_factory, script, HELLO)
    await rig.run(rig.state(), caller_input("hi this is asha speaking"))
    assert rig.langfuse.log
    assert "asha" not in repr(rig.langfuse.log).lower()
    assert any(r.get("session_id") == str(rig.conv.id) for r in rig.langfuse.log)


async def test_logs_have_no_transcript_text(session_factory) -> None:
    rig = await make_rig(session_factory, [[content("Sure, quokka."), usage(5, 8)]], HELLO)
    with structlog.testing.capture_logs() as logs:
        await rig.run(rig.state(), caller_input("my phrase is zebra"))
    assert logs
    assert "zebra" not in repr(logs) and "quokka" not in repr(logs)


async def test_cancel_persists_interrupted_turn(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    gen = rig.deps_run(rig.state(), caller_input())
    async for ev in gen:
        if isinstance(ev, bytes):
            break
    await gen.aclose()
    await asyncio.sleep(0)
    async with session_factory() as s:
        run = (await s.execute(select(AgentRun))).scalar_one()
        msg = (await s.execute(select(Message).where(col(Message.role) == MessageRole.assistant))).scalar_one()
        llm = (await s.execute(select(UsageEvent).where(col(UsageEvent.stage) == Stage.llm))).scalars().all()
    assert run.interrupted and msg.interrupted and len(llm) == 1
    assert isinstance(rig.chats["front"], SpyChat)


async def test_greeting_writes_one_greet_sample_and_no_e2e(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    await rig.run(rig.state(), greeting_input())
    async with session_factory() as s:
        stages = [r.stage for r in (await s.execute(select(LatencySample))).scalars().all()]
    assert stages.count(Stage.greet) == 1 and Stage.e2e not in stages


async def test_first_caller_turn_gap_recorded_with_index(session_factory) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    state = rig.state()
    await rig.run(state, greeting_input())
    await rig.run(state, caller_input(speech_end_at=rig.clock() - 0.3))
    async with session_factory() as s:
        runs = (await s.execute(select(AgentRun).order_by(col(AgentRun.index)))).scalars().all()
    assert [(r.index, r.kind) for r in runs] == [(0, TurnKind.greeting), (1, TurnKind.caller)]
    assert runs[0].gap_ms is None and runs[1].gap_ms is not None and runs[1].gap_ms >= 300
