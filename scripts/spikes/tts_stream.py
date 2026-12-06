"""Measure Sarvam streaming TTS (D-TTS-1..6). Opt-in: VAP_LIVE=1. Cap: 3000 chars, about INR 6."""

import asyncio
import base64
import hashlib
import json
import statistics
import sys
import time
from contextlib import AsyncExitStack
from decimal import Decimal
from pathlib import Path
from typing import Any

from sarvamai import AsyncSarvamAI

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # run as a plain script
from scripts.live._guard import SpendGuard, require_live  # noqa: E402

MODEL = "bulbul:v4-flash"
EN = ("en-IN", "simran_en_customer")
HI = ("hi-IN", "aparna_hi_customer")
SENTENCES = [
    "Thanks for calling, how can I help you today?",
    "Let me look up your refund request right now.",
    "I can see the order was placed on Monday.",
    "The refund will reach your account in three days.",
    "Is there anything else I can do for you?",
]
LONG = "This is a long answer that keeps going so we can interrupt it midway. " * 4
IDLE_S = 4.0
guard = SpendGuard(Decimal("6"), max_audio_s=0, max_tts_chars=3000, max_llm_calls=0)
out: dict[str, Any] = {}


def ms(t0: float) -> float:
    return round((time.perf_counter() - t0) * 1000, 1)


async def open_ws(
    stack: AsyncExitStack, client: AsyncSarvamAI, lang_speaker: tuple[str, str], **cfg: Any
) -> Any:
    t0 = time.perf_counter()
    ws = await stack.enter_async_context(
        client.text_to_speech_streaming.connect(model=MODEL, send_completion_event=True)
    )
    connect_ms = ms(t0)
    await ws.configure(
        target_language_code=lang_speaker[0],
        speaker=lang_speaker[1],
        speech_sample_rate=cfg.get("rate", 24000),
        output_audio_codec=cfg.get("codec", "linear16"),
        min_buffer_size=cfg.get("min_buffer", 50),
    )
    ws.connect_ms = connect_ms
    return ws


async def collect(ws: Any, t0: float, idle: float = IDLE_S) -> dict[str, Any]:
    """Read messages until a final event or `idle` seconds of silence."""
    r: dict[str, Any] = {"chunks": 0, "bytes": 0, "events": [], "errors": []}
    while True:
        try:
            msg = await asyncio.wait_for(ws.recv(), timeout=idle)
        except TimeoutError:
            r["ended"] = "idle"
            return r
        if msg.type == "audio":
            raw = base64.b64decode(msg.data.audio)
            if r["chunks"] == 0:
                r.update(ttfb_ms=ms(t0), content_type=msg.data.content_type, head=raw[:4].hex())
            r["chunks"] += 1
            r["bytes"] += len(raw)
            r["last_chunk_ms"] = ms(t0)
        elif msg.type == "event":
            r["events"].append({"event_type": msg.data.event_type, "at_ms": ms(t0)})
            r["ended"] = "final"
            return r
        else:
            r["errors"].append(msg.data.message)


async def say(ws: Any, text: str, *, flush: bool = True, idle: float = IDLE_S) -> dict[str, Any]:
    guard.charge_tts(len(text))
    t0 = time.perf_counter()
    await ws.convert(text)
    if flush:
        await ws.flush()
    return {"chars": len(text), **await collect(ws, t0, idle)}


async def pcm_hash(ws: Any, text: str) -> str:
    guard.charge_tts(len(text))
    await ws.convert(text)
    await ws.flush()
    digest = hashlib.sha256()
    while True:
        msg = await asyncio.wait_for(ws.recv(), timeout=IDLE_S)
        if msg.type == "audio":
            digest.update(base64.b64decode(msg.data.audio))
        elif msg.type == "event":
            return digest.hexdigest()[:12]


async def switch_check(client: AsyncSarvamAI) -> None:
    """D-TTS-3: does configure() mid-connection change the voice? temperature 0.01 for near-determinism."""
    text = "आपका रिफंड तीन दिन में आ जाएगा।"
    hi_cfg: dict[str, Any] = {"target_language_code": HI[0], "speaker": HI[1], "temperature": 0.01}
    en_cfg: dict[str, Any] = {"target_language_code": EN[0], "speaker": EN[1], "temperature": 0.01}
    res: dict[str, str] = {}
    async with AsyncExitStack() as stack:
        ws = await stack.enter_async_context(
            client.text_to_speech_streaming.connect(model=MODEL, send_completion_event=True)
        )
        await ws.configure(**en_cfg, output_audio_codec="linear16", speech_sample_rate=24000)
        res["en_voice_a"] = await pcm_hash(ws, text)
        res["en_voice_b"] = await pcm_hash(ws, text)
        await ws.configure(**hi_cfg, output_audio_codec="linear16", speech_sample_rate=24000)
        res["after_switch_to_hi"] = await pcm_hash(ws, text)
        # an invalid speaker on a live socket proves the mid-connection config is parsed and validated
        await ws.configure(
            target_language_code=EN[0], speaker="nobody_en_none", output_audio_codec="linear16"
        )
        guard.charge_tts(len("Hello."))
        await ws.convert("Hello.")
        await ws.flush()
        msgs = []
        for _ in range(3):
            try:
                m = await asyncio.wait_for(ws.recv(), timeout=3)
            except TimeoutError:
                break
            except Exception as exc:  # noqa: BLE001 - spike: record how the socket ended
                msgs.append(["closed", type(exc).__name__])
                break
            msgs.append([m.type, getattr(m.data, "message", None) or getattr(m.data, "event_type", "audio")])
        res["bad_speaker_replies"] = msgs  # type: ignore[assignment]
    async with AsyncExitStack() as stack:
        ws = await stack.enter_async_context(
            client.text_to_speech_streaming.connect(model=MODEL, send_completion_event=True)
        )
        await ws.configure(**hi_cfg, output_audio_codec="linear16", speech_sample_rate=24000)
        res["fresh_hi_socket"] = await pcm_hash(ws, text)
    print(json.dumps({"switch": res, "spent_inr": str(guard.spent_inr)}, indent=1))  # noqa: T201


async def main() -> None:
    client = AsyncSarvamAI(api_subscription_key=require_live("tts_stream"))
    if "switch" in sys.argv:
        await switch_check(client)
        return

    async with AsyncExitStack() as stack:
        ws = await open_ws(stack, client, EN)
        out["connect_ms_first"] = ws.connect_ms
        # D-TTS-1/2/4/6: five sentences on one connection, flush each, completion events on
        runs = [await say(ws, s) for s in SENTENCES]
        out["sentences"] = runs
        ttfbs = [r["ttfb_ms"] for r in runs if "ttfb_ms" in r]
        out["ttfb_p50_ms"] = statistics.median(ttfbs) if ttfbs else None
        # D-TTS-4: short text without flush (below min_buffer_size=50), then flush
        out["short_no_flush"] = await say(ws, "Okay.", flush=False, idle=3.0)
        t0 = time.perf_counter()
        await ws.flush()
        out["short_flush_after_wait"] = await collect(ws, t0)
        out["short_flush_once"] = await say(ws, "Okay.")

    # D-TTS-5: barge-in by closing mid-stream, then reconnect
    async with AsyncExitStack() as stack:
        ws = await open_ws(stack, client, EN)
        guard.charge_tts(len(LONG))
        await ws.convert(LONG)
        await ws.flush()
        chunks = 0
        t0 = time.perf_counter()
        while chunks < 2:
            msg = await asyncio.wait_for(ws.recv(), timeout=IDLE_S)
            chunks += msg.type == "audio"
        out["barge_in_first2_chunks_ms"] = ms(t0)
        t_close = time.perf_counter()
    out["barge_in_close_ms"] = ms(t_close)
    async with AsyncExitStack() as stack:
        t0 = time.perf_counter()
        ws = await open_ws(stack, client, EN)
        r = await say(ws, SENTENCES[0])
        out["reconnect_to_first_audio_ms"] = ms(t0)
        out["reconnect_connect_ms"] = ws.connect_ms
        out["reconnect_ttfb_ms"] = r.get("ttfb_ms")
    # D-TTS-1 fallback evidence: 16 kHz
    async with AsyncExitStack() as stack:
        ws = await open_ws(stack, client, EN, rate=16000)
        out["linear16_16k"] = await say(ws, SENTENCES[4])
    out["spent_inr"] = str(guard.spent_inr)
    print(json.dumps(out, indent=1, ensure_ascii=False))  # noqa: T201


asyncio.run(main())
