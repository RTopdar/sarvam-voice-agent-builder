"""Manual Langfuse tracing: one trace per turn, the caller's name never leaves the process.

The LangChain Langfuse callback is deliberately not used: it would ship the system prompt, which
carries the caller's name. Generations are written here with redacted input and output. The name can
only be redacted from Latin-script English: for any other call or text, only lengths are sent.
"""

import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any
from uuid import UUID

import structlog
from langfuse import Langfuse, propagate_attributes

from vap.services.runtime_prompt import CallerContext

log = structlog.get_logger()
CALLER_PLACEHOLDER = "[caller]"
LAST_LATIN_CODEPOINT = 0x24F  # end of Latin Extended-B


class TurnSpan:
    """The Langfuse span of one turn; every method is a no-op when tracing is off or failed."""

    def __init__(self, tracer: "CallTracer", span: Any | None) -> None:
        self._tracer, self._span = tracer, span
        self.trace_id: str | None = getattr(span, "trace_id", None)

    def generation(self, name: str, model: str, prompt: Any, output: str, usage: dict[str, int]) -> None:
        """Record one LLM pass with its prompt and reply, both redacted, and its token usage."""
        self._safe(
            lambda sp: sp.start_observation(
                name=name, as_type="generation", model=model, usage_details=usage,
                input=self._tracer.redact_any(prompt), output=self._tracer.redact(output),
            ).end()  # fmt: skip
        )

    def event(self, name: str, metadata: dict[str, Any]) -> None:
        self._safe(lambda sp: sp.start_observation(name=name, as_type="event", metadata=metadata).end())

    def _safe(self, call: Callable[[Any], object]) -> None:
        if self._span is None:
            return
        try:
            call(self._span)
        except Exception as exc:  # noqa: BLE001  # tracing must never break a call
            log.warning("tracing_failed", error=type(exc).__name__)


class CallTracer:
    """Opens one Langfuse trace per turn for a call. `langfuse=None` turns tracing off entirely."""

    def __init__(self, langfuse: Langfuse | None, conversation_id: UUID, caller: CallerContext) -> None:
        self._langfuse, self._session_id = langfuse, str(conversation_id)
        self._english = caller.language.startswith("en-")
        caller_name = caller.name
        # privacy: the caller's full name and each of its words are redacted from everything traced
        parts = [caller_name or "", *(caller_name or "").split()]
        names = sorted({p for p in parts if p}, key=len, reverse=True)
        # whole words only, so "Jo" is hidden but "Jones" is not touched
        body = "|".join(re.escape(n) for n in names)
        self._pattern = re.compile(rf"(?<!\w)(?:{body})(?!\w)", re.IGNORECASE) if names else None

    def redact(self, text: str) -> str:
        """Replace the caller's name in `text` with `[caller]`, or all of `text` with its length."""
        # privacy: speech recognition and the model write the name in native script, which we cannot match
        if not self._english or (
            not text.isascii() and any(c.isalpha() and ord(c) > LAST_LATIN_CODEPOINT for c in text)
        ):
            return f"[{len(text)} chars]"
        return self._pattern.sub(CALLER_PLACEHOLDER, text) if self._pattern else text

    def redact_any(self, value: Any) -> Any:
        """`redact` applied to every string inside a nested dict or list; other values pass through."""
        if isinstance(value, str):
            return self.redact(value)
        if isinstance(value, dict):
            return {k: self.redact_any(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.redact_any(v) for v in value]
        return value

    @contextmanager
    def turn(self, turn_id: UUID, agent_name: str) -> Iterator[TurnSpan]:
        """Context manager around one turn: yields its span and ends it on exit, even on error."""
        span = None
        if self._langfuse is not None:
            try:
                with propagate_attributes(session_id=self._session_id, trace_name="turn"):
                    span = self._langfuse.start_observation(
                        name="turn", as_type="span", metadata={"turn_id": str(turn_id), "agent": agent_name}
                    )
            except Exception as exc:  # noqa: BLE001
                log.warning("tracing_failed", error=type(exc).__name__)
                span = None
        try:
            yield TurnSpan(self, span)
        finally:
            if span is not None:
                try:
                    span.end()
                except Exception as exc:  # noqa: BLE001
                    log.warning("tracing_failed", error=type(exc).__name__)
