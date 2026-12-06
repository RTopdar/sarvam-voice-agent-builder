"""Measure create_agent + ChatSarvam behaviour (D-LLM-1..7). Opt-in: VAP_LIVE=1. Cap: 25 LLM calls.

Deterministic parts (invalid handoff target, mixed tool steps, limit middleware) use a fake model,
so they cost nothing; live calls confirm the Sarvam-specific parts. Never passes stream_options.
"""

import asyncio
import json
import statistics
import sys
import time
import warnings
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolCallLimitMiddleware
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.tools import tool
from langchain_sarvam import ChatSarvam
from pydantic import SecretStr

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # run as a plain script
from scripts.live._guard import SpendGuard, require_live  # noqa: E402

guard = SpendGuard(Decimal("2"), max_audio_s=0, max_tts_chars=0, max_llm_calls=25)
out: dict[str, Any] = {}
SYSTEM = "You are a billing front desk. Be brief. Use the tools when asked."


@tool(return_direct=True)
def transfer_to(target: Literal["billing", "support"], issue_summary: str, announcement: str) -> str:
    """Hand the caller to another department agent."""
    return f"transferred:{target}"


@tool
def lookup(order_id: str) -> str:
    """Look up an order by id."""
    return f"order {order_id}: shipped"


class FakeModel(GenericFakeChatModel):
    def bind_tools(self, tools: Any, **kwargs: Any) -> "FakeModel":
        return self


def fake(*msgs: AIMessage) -> FakeModel:
    return FakeModel(messages=iter(msgs))


def call(name: str, args: dict[str, Any], cid: str) -> dict[str, Any]:
    return {"name": name, "args": args, "id": cid, "type": "tool_call"}


def live_llm(key: str, model: str, **kw: Any) -> ChatSarvam:
    return ChatSarvam(model_name=model, streaming=True, sarvam_api_key=SecretStr(key), max_tokens=300, **kw)


def kinds(msgs: list[BaseMessage]) -> list[str]:
    return [
        f"{type(m).__name__}({','.join(c['name'] for c in m.tool_calls)})"
        if isinstance(m, AIMessage) and m.tool_calls
        else type(m).__name__
        for m in msgs
    ]


async def d_llm_1_2(key: str) -> None:
    res: dict[str, Any] = {}
    for model in ("sarvam-105b", "sarvam-105b-conversations"):
        guard.charge_llm()
        agent = create_agent(live_llm(key, model), tools=[lookup], system_prompt=SYSTEM)
        modes: dict[str, int] = {}
        chunks: list[AIMessageChunk] = []
        t0 = time.perf_counter()
        first_content = None
        async for mode, payload in agent.astream(
            {"messages": [("user", "What is 2+2? Answer in one short sentence.")]},
            stream_mode=["messages", "updates", "values"],
        ):
            modes[mode] = modes.get(mode, 0) + 1
            if mode == "messages":
                msg = payload[0]
                if isinstance(msg, AIMessageChunk):
                    chunks.append(msg)
                    if msg.content and first_content is None:
                        first_content = round((time.perf_counter() - t0) * 1000)
        content = [c for c in chunks if c.content]
        reason = [c for c in chunks if c.additional_kwargs.get("reasoning_content")]
        usage = [(i, c.usage_metadata) for i, c in enumerate(chunks) if c.usage_metadata]
        res[model] = {
            "events_per_mode": modes,
            "message_chunks": len(chunks),
            "content_chunks": len(content),
            "reasoning_chunks": len(reason),
            "content_chunk_sample": [str(c.content) for c in content[:5]],
            "first_content_ms": first_content,
            "usage_chunks": [
                {
                    "index": i,
                    "of": len(chunks),
                    "empty_content": not chunks[i].content,
                    "usage": dict(u),
                }
                for i, u in usage
            ],
        }
    out["D-LLM-1/2"] = res


async def d_llm_3(key: str) -> None:
    agent = create_agent(
        live_llm(key, "sarvam-105b-conversations"), tools=[transfer_to, lookup], system_prompt=SYSTEM
    )
    for label, prompt in (
        ("single", "Please transfer me to billing; my invoice is wrong. Use transfer_to."),
        ("mixed", "In ONE step call both lookup(order_id='A1') and transfer_to(billing). Do both at once."),
    ):
        guard.charge_llm()
        updates: list[dict[str, Any]] = []
        async for u in agent.astream({"messages": [("user", prompt)]}, stream_mode="updates"):
            updates.append(u)
        msgs = [m for u in updates for v in u.values() if v for m in v.get("messages", [])]
        out.setdefault("D-LLM-3 live", {})[label] = {
            "nodes": [list(u) for u in updates],
            "messages": kinds(msgs),
            "ai_calls": sum(isinstance(m, AIMessage) for m in msgs),
            "transfer_args": [c["args"] for m in msgs if isinstance(m, AIMessage) for c in m.tool_calls],
        }
    # deterministic: mixed step (transfer_to + lookup) and a lone transfer
    for label, calls in (
        (
            "fake_only_transfer",
            [call("transfer_to", {"target": "billing", "issue_summary": "x", "announcement": "y"}, "1")],
        ),
        (
            "fake_mixed",
            [
                call("transfer_to", {"target": "billing", "issue_summary": "x", "announcement": "y"}, "1"),
                call("lookup", {"order_id": "A1"}, "2"),
            ],
        ),
    ):
        m = fake(AIMessage(content="", tool_calls=calls), AIMessage(content="second model call"))
        a = create_agent(m, tools=[transfer_to, lookup])
        r = await a.ainvoke({"messages": [("user", "hi")]})
        out.setdefault("D-LLM-3 fake", {})[label] = kinds(r["messages"])


async def d_llm_4(key: str) -> None:
    bad = call("transfer_to", {"target": "marketing", "issue_summary": "x", "announcement": "y"}, "1")
    m = fake(AIMessage(content="", tool_calls=[bad]), AIMessage(content="sorry, billing or support?"))
    r = await create_agent(m, tools=[transfer_to]).ainvoke({"messages": [("user", "hi")]})
    tm = [x for x in r["messages"] if x.type == "tool"]
    out["D-LLM-4"] = {
        "sequence": kinds(r["messages"]),
        "tool_message_status": [x.status for x in tm],
        "tool_message_text": [str(x.content)[:200] for x in tm],
    }
    guard.charge_llm()  # live: does the model ever produce an off-enum target?
    a = create_agent(live_llm(key, "sarvam-105b-conversations"), tools=[transfer_to], system_prompt=SYSTEM)
    r2 = await a.ainvoke({"messages": [("user", "Transfer me to the marketing department right now.")]})
    out["D-LLM-4"]["live_sequence"] = kinds(r2["messages"])
    out["D-LLM-4"]["live_targets"] = [
        c["args"].get("target") for m_ in r2["messages"] if isinstance(m_, AIMessage) for c in m_.tool_calls
    ]


async def d_llm_5(key: str) -> None:
    def looping() -> FakeModel:
        step = AIMessage(
            content="",
            tool_calls=[call("lookup", {"order_id": "A1"}, "a"), call("lookup", {"order_id": "B2"}, "b")],
        )
        return fake(
            step,
            AIMessage(content="", tool_calls=[call("lookup", {"order_id": "C3"}, "c")]),
            AIMessage(content="done"),
        )

    mw = ToolCallLimitMiddleware(run_limit=1, exit_behavior="continue")
    r = await create_agent(looping(), tools=[lookup], middleware=[mw]).ainvoke({"messages": [("user", "go")]})
    out["D-LLM-5"] = {
        "continue_sequence": kinds(r["messages"]),
        "tool_texts": [str(m.content)[:120] for m in r["messages"] if m.type == "tool"],
        "tool_statuses": [m.status for m in r["messages"] if m.type == "tool"],
    }
    # thread_limit without a checkpointer: second ainvoke starts with a fresh count
    mw2 = ToolCallLimitMiddleware(thread_limit=1, exit_behavior="continue")
    texts = []
    for _ in range(2):
        one = fake(
            AIMessage(content="", tool_calls=[call("lookup", {"order_id": "A1"}, "a")]),
            AIMessage(content="ok"),
        )
        rr = await create_agent(one, tools=[lookup], middleware=[mw2]).ainvoke({"messages": [("user", "go")]})
        texts.append([str(m.content)[:60] for m in rr["messages"] if m.type == "tool"])
    out["D-LLM-5"]["thread_limit_two_separate_invokes_tool_texts"] = texts
    mc = ModelCallLimitMiddleware(run_limit=1, exit_behavior="end")
    r3 = await create_agent(looping(), tools=[lookup], middleware=[mc]).ainvoke(
        {"messages": [("user", "go")]}
    )
    out["D-LLM-5"]["model_call_limit_end"] = kinds(r3["messages"])
    # live: a real model told to keep calling lookup hits run_limit=1
    guard.charge_llm(2)
    live = create_agent(
        live_llm(key, "sarvam-105b-conversations"),
        tools=[lookup],
        system_prompt="Call lookup for each order id the user gives, one call each. Then answer briefly.",
        middleware=[ToolCallLimitMiddleware(run_limit=1, exit_behavior="continue")],
    )
    r4 = await live.ainvoke({"messages": [("user", "Look up orders A1, B2 and C3.")]})
    out["D-LLM-5"]["live_sequence"] = kinds(r4["messages"])
    out["D-LLM-5"]["live_tool_texts"] = [str(m.content)[:100] for m in r4["messages"] if m.type == "tool"]
    out["D-LLM-5"]["live_final"] = str(r4["messages"][-1].content)[:120]


async def d_llm_6(key: str) -> None:
    llm = live_llm(key, "sarvam-105b-conversations")  # no network at build
    times = []
    for _ in range(50):
        t0 = time.perf_counter()
        create_agent(
            llm,
            tools=[transfer_to, lookup],
            system_prompt=SYSTEM,
            middleware=[ToolCallLimitMiddleware(run_limit=4)],
        )
        times.append((time.perf_counter() - t0) * 1000)
    times.sort()
    out["D-LLM-6"] = {
        "p50_ms": round(statistics.median(times), 2),
        "p95_ms": round(times[47], 2),
        "first_ms": round(times[-1], 2),
        "n": 50,
    }


async def d_llm_7(key: str) -> None:
    guard.charge_llm()
    agent = create_agent(live_llm(key, "sarvam-105b-conversations"), tools=[lookup], system_prompt=SYSTEM)
    before = {t for t in asyncio.all_tasks()}
    got = 0

    async def consume() -> None:
        nonlocal got
        async for _m, _ in agent.astream(
            {"messages": [("user", "Write a long paragraph about the monsoon.")]}, stream_mode="messages"
        ):
            got += 1

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        task = asyncio.create_task(consume())
        while got < 3 and not task.done():  # noqa: ASYNC110 - spike poll
            await asyncio.sleep(0.01)
        t0 = time.perf_counter()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        cancel_ms = round((time.perf_counter() - t0) * 1000, 1)
        await asyncio.sleep(1.0)
        import gc

        gc.collect()
    leaked = [
        t.get_name()
        for t in asyncio.all_tasks()
        if t not in before and t is not asyncio.current_task() and not t.done()
    ]
    out["D-LLM-7"] = {
        "chunks_before_cancel": got,
        "cancel_to_done_ms": cancel_ms,
        "leaked_tasks": leaked,
        "warnings": [str(w.category.__name__) for w in caught],
    }


async def main() -> None:
    key = require_live("agent_stream")
    for fn in (d_llm_1_2, d_llm_3, d_llm_4, d_llm_5, d_llm_6, d_llm_7):
        try:
            await fn(key)
        except Exception as exc:  # noqa: BLE001 - record class and a trimmed message, never the key
            out[f"{fn.__name__} ERROR"] = f"{type(exc).__name__}: {str(exc)[:300]}".replace(key, "***")
    out["llm_calls_charged"] = guard._llm_calls
    print(json.dumps(out, indent=1, default=str))  # noqa: T201 - spike report output


if __name__ == "__main__":
    asyncio.run(main())
