"""Measure Sarvam realtime STT (D-STT-1..6). Opt-in: VAP_LIVE=1. Cap: 120 s audio, about INR 1.

Usage: VAP_LIVE=1 uv run python scripts/spikes/stt_realtime.py --partials --endpointing ...
"""

import argparse
import asyncio
import base64
import json
import statistics
import sys
import time
import wave
from array import array
from decimal import Decimal
from pathlib import Path
from typing import Any

from sarvamai import AsyncSarvamAI

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # run as a plain script
from scripts.live._guard import SpendGuard, require_live  # noqa: E402

AUDIO = Path(__file__).resolve().parents[2] / "tests/fixtures/audio"
CHUNK_MS = 32
HANGOVER_MS = 700
MODEL = "saaras:v4"
guard = SpendGuard(Decimal("1.5"), max_audio_s=120, max_tts_chars=0, max_llm_calls=0)
FIX = {"en": ("en-IN", "en_account_16k.wav"), "hi": ("hi-IN", "hi_greeting_16k.wav")}


def load(name: str) -> bytes:
    with wave.open(str(AUDIO / FIX[name][1])) as w:
        return w.readframes(w.getnframes())


def decimate_8k(pcm: bytes) -> bytes:
    s = array("h", pcm)  # average pairs: a crude low-pass, good enough for a spike
    return array("h", [(s[i] + s[i + 1]) // 2 for i in range(0, len(s) - 1, 2)]).tobytes()


def onset_ms(pcm: bytes, rate: int, threshold: int = 500) -> float:
    s = array("h", pcm)
    return next((i * 1000 / rate for i, v in enumerate(s) if abs(v) > threshold), 0.0)


def silence(ms_: int, rate: int) -> bytes:
    return bytes(2 * rate * ms_ // 1000)


class Session:
    """One STT socket plus a reader task that timestamps every inbound event."""

    def __init__(self, ws: Any, connect_ms: float, rate: int) -> None:
        self.ws, self.connect_ms, self.rate = ws, connect_ms, rate
        self.events: list[tuple[float, dict[str, Any]]] = []
        self.closed: str | None = None
        self.reader = asyncio.create_task(self._read())

    async def _read(self) -> None:
        try:
            while True:
                msg = await self.ws.recv()
                d = msg.model_dump() if hasattr(msg, "model_dump") else dict(msg)
                self.events.append((time.perf_counter(), d))
        except Exception as exc:  # noqa: BLE001 - close frame ends the stream
            self.closed = f"{type(exc).__name__}: {str(exc)[:120]}"

    def of(self, event: str, since: float = 0.0) -> list[tuple[float, dict[str, Any]]]:
        return [(t, d) for t, d in self.events if d.get("event") == event and t >= since]

    async def send_pcm(self, pcm: bytes) -> None:
        """Send base64 PCM in ~32 ms chunks paced in real time; charges the spend guard."""
        guard.charge_stt(len(pcm) / 2 / self.rate)
        step = 2 * self.rate * CHUNK_MS // 1000
        t0 = time.perf_counter()
        for n, i in enumerate(range(0, len(pcm), step)):
            b64 = base64.b64encode(pcm[i : i + step]).decode()
            await self.ws.send_realtime_audio_input(_audio(b64))
            await asyncio.sleep(max(0.0, t0 + (n + 1) * CHUNK_MS / 1000 - time.perf_counter()))

    async def wait_for(
        self,
        event: str,
        since: float,
        timeout: float,  # noqa: ASYNC109
    ) -> float | None:
        deadline = time.perf_counter() + timeout
        while time.perf_counter() < deadline:
            if hits := self.of(event, since):
                return hits[0][0]
            await asyncio.sleep(0.005)
        return None

    async def finish(self) -> dict[str, Any]:
        """Send `end`, return the session.end payload (audio_duration_s is the billed quantity)."""
        if self.closed is None:
            await self.ws.send_realtime_end(_end())
            await asyncio.wait([self.reader], timeout=5)
        ends = [d for _, d in self.events if d.get("event") == "session.end"]
        return ends[-1] if ends else {"missing": True, "closed": self.closed}


def _audio(b64: str) -> Any:
    from sarvamai.types import RealtimeAudioInput

    return RealtimeAudioInput(audio=b64)


def _end() -> Any:
    from sarvamai.types import RealtimeEnd

    return RealtimeEnd()


def _msg(name: str) -> Any:
    import sarvamai.types as t

    return getattr(t, name)()


def ms(a: float, b: float) -> float:
    return round((b - a) * 1000, 1)


class Opener:
    def __init__(self, client: AsyncSarvamAI) -> None:
        self.client = client
        self.stacks: list[Any] = []

    async def open(self, lang: str = "en-IN", rate: int = 16000, **params: Any) -> Session:
        cm = self.client.speech_to_text_realtime_streaming.connect(
            language_code=lang, model=MODEL, sample_rate=str(rate), **params
        )
        t0 = time.perf_counter()
        ws = await cm.__aenter__()
        connect_ms = ms(t0, time.perf_counter())
        self.stacks.append(cm)
        return Session(ws, connect_ms, rate)

    async def close(self) -> None:
        for cm in self.stacks:
            try:
                await cm.__aexit__(None, None, None)
            except Exception:  # noqa: BLE001, S110 - already closed by the server
                pass


async def utterance(
    s: Session, pcm: bytes, *, manual: bool, flush_after: float | None = None
) -> dict[str, Any]:
    """Send speech + 700 ms hangover (gated audio), signal eos, wait for the final."""
    t_begin = time.perf_counter()
    lead = onset_ms(pcm, s.rate)
    if manual:
        await s.ws.send_realtime_speech_start(_msg("RealtimeSpeechStart"))
    await s.send_pcm(pcm + silence(HANGOVER_MS, s.rate))
    eos = time.perf_counter()
    if manual:
        await s.ws.send_realtime_speech_end(_msg("RealtimeSpeechEnd"))
    final_t = await s.wait_for("transcript.final", t_begin, flush_after or 8.0)
    flushed = False
    if final_t is None and not manual:
        await s.ws.send_realtime_flush(_msg("RealtimeFlush"))
        flushed = True
        final_t = await s.wait_for("transcript.final", t_begin, 6.0)
    partials = [(t, d) for t, d in s.of("transcript.partial", t_begin)]
    final = [(t, d) for t, d in s.of("transcript.final", t_begin)]
    return {
        "lead_silence_ms": round(lead),
        "n_partials": len(partials),
        "first_partial_after_onset_ms": ms(t_begin + lead / 1000, partials[0][0]) if partials else None,
        "first_text_partial_after_onset_ms": next(
            (ms(t_begin + lead / 1000, t) for t, d in partials if d["text"].strip()), None
        ),
        "eos_to_final_ms": ms(eos, final_t) if final_t else None,
        "needed_flush": flushed,
        "partial_texts": [d["text"][:60] for _, d in partials],
        "final": final[0][1] if final else None,
        "vad_events": [d["event"] for _, d in s.events if str(d.get("event")).startswith("vad.")],
    }


def cumulative(texts: list[str]) -> str:
    pairs = list(zip(texts, texts[1:], strict=False))
    grow = sum(b.startswith(a) and len(b) > len(a) for a, b in pairs)
    same = sum(a == b for a, b in pairs)
    return f"{len(pairs)} steps: {grow} extend previous, {same} identical, {len(pairs) - grow - same} other"


def trunc(d: dict[str, Any] | None) -> dict[str, Any] | None:
    return {k: (v[:60] if isinstance(v, str) else v) for k, v in d.items()} if d else d


async def m_partials(o: Opener, out: dict[str, Any]) -> None:
    s = await o.open("en-IN", endpointing="manual")
    r = await utterance(s, load("en"), manual=True)
    r["cumulative_check"] = cumulative(r["partial_texts"])
    r["sample_events"] = [trunc(d) for _, d in s.events[:4]]
    r["session_end"] = await s.finish()
    r["final"] = trunc(r["final"])
    out["partials"] = r


async def m_endpointing(o: Opener, out: dict[str, Any]) -> None:
    res: dict[str, Any] = {}
    for lang in ("en", "hi"):
        for mode in ("manual", "vad"):
            s = await o.open(FIX[lang][0], endpointing=mode)
            r = await utterance(s, load(lang), manual=mode == "manual", flush_after=3.0)
            r["final"] = trunc(r["final"])
            r["session_end"] = await s.finish()
            res[f"{lang}_{mode}"] = r
    out["endpointing"] = res


async def m_connect(o: Opener, out: dict[str, Any]) -> None:
    times = []
    for _ in range(5):
        s = await o.open("hi-IN", endpointing="manual")
        times.append(s.connect_ms)
        await s.finish()
    out["connect_ms"] = {"all": times, "p50": statistics.median(times)}
    s = await o.open("hi-IN", endpointing="manual")
    utts = []
    for gap in (5, 20, 0):  # gaps under 60 s between utterances on one socket
        utts.append(await utterance(s, load("hi"), manual=True))
        utts[-1]["final"] = trunc(utts[-1]["final"])
        await asyncio.sleep(gap)
    out["warm_multi_utterance"] = {
        "utterances": [(u["eos_to_final_ms"], (u["final"] or {}).get("text")) for u in utts],
        "closed": s.closed,
        "session_end": await s.finish(),
    }
    # 65 s of no audio at all: does the server close, and with what?
    idle = await o.open("hi-IN", endpointing="manual")
    t0 = time.perf_counter()
    await asyncio.wait([idle.reader], timeout=70)
    out["idle_close"] = {
        "closed_after_s": round(time.perf_counter() - t0, 1) if idle.closed else None,
        "closed": idle.closed,
        "events": [trunc(d) for _, d in idle.events],
    }


async def m_billing(o: Opener, out: dict[str, Any]) -> None:
    res: dict[str, Any] = {}
    for label, extra_s in (("speech_only", 0), ("speech_plus_3s_silence", 3)):
        s = await o.open("hi-IN", endpointing="manual")
        await s.ws.send_realtime_speech_start(_msg("RealtimeSpeechStart"))
        pcm = load("hi")
        await s.send_pcm(pcm + silence(extra_s * 1000, s.rate))
        await s.ws.send_realtime_speech_end(_msg("RealtimeSpeechEnd"))
        await s.wait_for("transcript.final", 0, 6.0)
        res[label] = {"sent_s": round(len(pcm) / 32000 + extra_s, 2), "session_end": await s.finish()}
    out["billing"] = res


async def m_rate8k(o: Opener, out: dict[str, Any]) -> None:
    s = await o.open("en-IN", rate=8000, endpointing="manual")
    r = await utterance(s, decimate_8k(load("en")), manual=True)
    r["final"] = trunc(r["final"])
    r["session_end"] = await s.finish()
    out["rate8k"] = r


async def m_stream_type(o: Opener, out: dict[str, Any]) -> None:
    res: dict[str, Any] = {}
    for st in ("fast", "balanced"):
        s = await o.open("en-IN", endpointing="manual", stream_type=st)
        r = await utterance(s, load("en"), manual=True)
        r["final"] = trunc(r["final"])
        r["session_end"] = await s.finish()
        res[st] = r
    out["stream_type"] = res


MODES = {
    "partials": m_partials,
    "endpointing": m_endpointing,
    "connect": m_connect,
    "billing": m_billing,
    "rate8k": m_rate8k,
    "stream_type": m_stream_type,
}


async def main() -> None:
    ap = argparse.ArgumentParser()
    for name in MODES:
        ap.add_argument(f"--{name.replace('_', '-')}", action="store_true")
    args = ap.parse_args()
    client = AsyncSarvamAI(api_subscription_key=require_live("stt_realtime"))
    o, out = Opener(client), {}
    try:
        for name, fn in MODES.items():
            if getattr(args, name):
                await fn(o, out)
    finally:
        await o.close()
        out["spent_inr"] = str(guard.spent_inr)
        print(json.dumps(out, indent=1, ensure_ascii=False, default=str))  # noqa: T201


if __name__ == "__main__":
    asyncio.run(main())
