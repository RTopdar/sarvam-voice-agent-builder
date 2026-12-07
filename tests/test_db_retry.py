import importlib
import inspect
import pkgutil
from datetime import date

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession
from tenacity import wait_none

import vap.repositories
from vap.core.retry import db_retry
from vap.models.agent import PromptTemplate
from vap.models.enums import TemplateKind
from vap.services import price_service, template_service


class _Orig(Exception):
    pgcode: str | None = None


class FlakySession:
    def __init__(self, failures: int, exc: Exception | None = None) -> None:
        self.failures, self.calls, self.rollbacks = failures, 0, 0
        self.exc = exc or OperationalError("s", {}, _Orig("connection reset"))

    async def rollback(self) -> None:
        self.rollbacks += 1


@db_retry
async def _op(session: FlakySession) -> str:
    session.calls += 1
    if session.calls <= session.failures:
        raise session.exc
    return "ok"


@pytest.fixture(autouse=True)
def _no_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_op.retry, "wait", wait_none())  # type: ignore[attr-defined]


async def test_transient_failure_retried_until_success() -> None:
    session = FlakySession(failures=2)
    assert await _op(session) == "ok"
    assert (session.calls, session.rollbacks) == (3, 2)


async def test_permanent_failure_stops_after_three_attempts() -> None:
    session = FlakySession(failures=99)
    with pytest.raises(OperationalError):
        await _op(session)
    assert session.calls == 3


async def test_non_transient_error_not_retried() -> None:
    session = FlakySession(failures=99, exc=IntegrityError("s", {}, _Orig("dup")))
    with pytest.raises(IntegrityError):
        await _op(session)
    assert session.calls == 1


async def test_deadlock_sqlstate_retried() -> None:
    orig = _Orig("deadlock")
    orig.pgcode = "40P01"
    session = FlakySession(failures=1, exc=IntegrityError("s", {}, orig))
    assert await _op(session) == "ok"


async def test_endpoint_returns_503_envelope_after_retries(
    client: AsyncClient, admin_headers: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    real, attempts = AsyncSession.execute, []

    async def flaky(self, statement, *a, **k):  # noqa: ANN001, ANN002, ANN003, ANN202
        if "prompt_template" in str(statement):
            attempts.append(1)
            raise OperationalError("s", {}, _Orig("server closed the connection"))
        return await real(self, statement, *a, **k)

    monkeypatch.setattr(AsyncSession, "execute", flaky)
    monkeypatch.setattr(template_service.list_templates.retry, "wait", wait_none())  # type: ignore[attr-defined]
    r = await client.get("/api/v1/admin/templates", headers=admin_headers)
    assert (r.status_code, len(attempts)) == (503, 3)
    assert r.json()["error"]["retryable"] is True
    assert r.headers["retry-after"] == "2"


async def test_failure_inside_a_transaction_is_not_retried_away(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    template = PromptTemplate(name="earlier", kind=TemplateKind.tone, body="b")
    session.add(template)
    await session.flush()
    real, failed = AsyncSession.execute, []

    async def flaky_once(self, statement, *a, **k):  # noqa: ANN001, ANN002, ANN003, ANN202
        if not failed and "FROM price" in str(statement):
            failed.append(1)
            raise OperationalError("s", {}, _Orig("connection reset"))
        return await real(self, statement, *a, **k)

    monkeypatch.setattr(AsyncSession, "execute", flaky_once)
    # a retry here would roll back the flushed row and let the caller commit without it
    with pytest.raises(OperationalError):
        await price_service.active_price_rows(session, "m", date(2026, 1, 1), "pro")
    assert await session.get(PromptTemplate, template.id) is not None


def test_repositories_never_retry() -> None:
    decorated = [
        f"{info.name}.{name}"
        for info in pkgutil.iter_modules(vap.repositories.__path__)
        for name, fn in vars(importlib.import_module(f"vap.repositories.{info.name}")).items()
        if inspect.iscoroutinefunction(fn) and hasattr(fn, "retry")
    ]
    assert decorated == []
