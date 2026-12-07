"""A transient DB error retries the whole turn unit, never part of it."""

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select
from tenacity import wait_none
from tests.fakes.chat import content, usage
from tests.fakes.pipeline import caller_input, make_rig

from vap.models import Message, UsageEvent
from vap.models.enums import MessageRole, Stage
from vap.runtime import turn_store
from vap.runtime.events import TurnDone
from vap.services import ledger_service

HELLO = [[content("Hello there."), usage(10, 8)]]


@pytest.fixture(autouse=True)
def _no_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    for unit in (turn_store.load_turn_context, turn_store._save_turn):  # noqa: SLF001
        monkeypatch.setattr(unit.retry, "wait", wait_none())  # type: ignore[attr-defined]


def fail_call(monkeypatch: pytest.MonkeyPatch, module: object, name: str, nth: int) -> list[int]:
    real, calls = getattr(module, name), []

    async def flaky(*args: object, **kwargs: object) -> object:
        calls.append(1)
        if len(calls) == nth:
            raise OperationalError("select", {}, Exception("connection lost"))
        return await real(*args, **kwargs)

    monkeypatch.setattr(module, name, flaky)
    return calls


async def test_transient_error_on_the_second_price_lookup_saves_every_row_once(
    session_factory, monkeypatch
) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    lookups = fail_call(monkeypatch, ledger_service, "active_price_rows", 2)
    out = await rig.run(rig.state(), caller_input(stt_audio_ms=1000))
    done = out[-1]
    assert isinstance(done, TurnDone) and len(lookups) == 5  # 2 on the failed attempt, 3 on the retry
    async with session_factory() as s:
        events = (await s.execute(select(UsageEvent))).scalars().all()
        messages = (await s.execute(select(Message).order_by(col(Message.created_at)))).scalars().all()
    assert sorted(e.stage.value for e in events) == [Stage.llm.value, Stage.stt.value, Stage.tts.value]
    assert [m.role for m in messages] == [MessageRole.user, MessageRole.assistant]
    assert len(done.usage) == 3


async def test_transient_error_before_the_turn_rereads_the_context(session_factory, monkeypatch) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    reads = fail_call(monkeypatch, turn_store, "count_tool_calls", 1)
    out = await rig.run(rig.state(), caller_input())
    assert isinstance(out[-1], TurnDone) and len(reads) == 2


async def test_commit_that_lands_but_reports_failure_is_not_written_twice(session_factory, monkeypatch) -> None:
    rig = await make_rig(session_factory, HELLO, HELLO)
    real, commits = AsyncSession.commit, []

    async def lost_ack(session: AsyncSession) -> None:
        await real(session)
        commits.append(1)
        if len(commits) == 2:  # 1 opens the turn, 2 saves it
            raise OperationalError("commit", {}, Exception("connection lost"))

    monkeypatch.setattr(AsyncSession, "commit", lost_ack)
    out = await rig.run(rig.state(), caller_input(stt_audio_ms=1000))
    done = out[-1]
    assert isinstance(done, TurnDone) and len(done.usage) == 3
    async with session_factory() as s:
        events = (await s.execute(select(UsageEvent))).scalars().all()
        messages = (await s.execute(select(Message))).scalars().all()
    assert len(events) == 3 and len(messages) == 2
