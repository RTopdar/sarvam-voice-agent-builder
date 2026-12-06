from collections.abc import AsyncIterator, Iterator
from typing import Any

from langchain_core.callbacks import AsyncCallbackManagerForLLMRun, CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult


def content(text: str) -> AIMessageChunk:
    return AIMessageChunk(content=text)


def reasoning(text: str) -> AIMessageChunk:
    return AIMessageChunk(content="", additional_kwargs={"reasoning_content": text})


def usage(input_tokens: int, output_tokens: int) -> AIMessageChunk:
    return AIMessageChunk(
        content="",
        usage_metadata={
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
        },
    )


def finish(reason: str) -> AIMessageChunk:
    return AIMessageChunk(content="", response_metadata={"finish_reason": reason})


def tool_calls(*calls: tuple[str, str, str]) -> AIMessageChunk:
    """(id, name, json args) per call, delivered whole in one chunk."""
    return AIMessageChunk(
        content="",
        tool_call_chunks=[
            {"id": cid, "name": name, "args": args, "index": i, "type": "tool_call_chunk"}
            for i, (cid, name, args) in enumerate(calls)
        ],
    )


class ScriptedChat(BaseChatModel):
    """Plays one scripted chunk list per model call; counts the calls it receives."""

    script: list[list[AIMessageChunk]]
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ScriptedChat":  # noqa: ARG002
        return self

    def _next(self) -> list[AIMessageChunk]:
        step = self.script[min(self.calls, len(self.script) - 1)]
        self.calls += 1
        return step

    def _generate(
        self, messages: list[BaseMessage], stop: list[str] | None = None,  # noqa: ARG002
        run_manager: CallbackManagerForLLMRun | None = None, **kwargs: Any,  # noqa: ARG002
    ) -> ChatResult:  # fmt: skip
        chunks = self._next()
        merged = chunks[0]
        for chunk in chunks[1:]:
            merged = merged + chunk
        return ChatResult(generations=[ChatGeneration(message=merged)])

    def _stream(
        self, messages: list[BaseMessage], stop: list[str] | None = None,  # noqa: ARG002
        run_manager: CallbackManagerForLLMRun | None = None, **kwargs: Any,  # noqa: ARG002
    ) -> Iterator[ChatGenerationChunk]:  # fmt: skip
        for chunk in self._next():
            yield ChatGenerationChunk(message=chunk)

    async def _astream(
        self, messages: list[BaseMessage], stop: list[str] | None = None,  # noqa: ARG002
        run_manager: AsyncCallbackManagerForLLMRun | None = None, **kwargs: Any,  # noqa: ARG002
    ) -> AsyncIterator[ChatGenerationChunk]:  # fmt: skip
        for chunk in self._next():
            yield ChatGenerationChunk(message=chunk)

