"""Real Sarvam TTS for 2 sentences via sarvam_tts_factory. VAP_LIVE=1, cap 200 chars."""

# ruff: noqa: S101

import asyncio
import sys
import time
from decimal import Decimal
from pathlib import Path

from pydantic import SecretStr

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # run as a plain script
from scripts.live._guard import SpendGuard, require_live  # noqa: E402

from vap.voice.protocols import TtsAudio, TtsConfig, TtsSegmentDone  # noqa: E402
from vap.voice.sarvam_tts import sarvam_tts_factory  # noqa: E402

SENTENCES = ["Thanks for calling, how can I help you today?", "Let me look up your refund right now."]


async def main() -> None:
    """Speak two sentences through the Sarvam TTS adapter and check that audio and completions come back."""
    key = require_live("check_tts")
    guard = SpendGuard(Decimal("1"), max_audio_s=0, max_tts_chars=200, max_llm_calls=0)
    for s in SENTENCES:
        guard.charge_tts(len(s))
    cfg = TtsConfig("bulbul:v4-flash", "simran_en_customer", "en-IN", 24000)
    session = await sarvam_tts_factory(SecretStr(key))(cfg)
    pcm_bytes, done, ttfb_ms = 0, 0, None
    try:
        t0 = time.perf_counter()  # the timer starts before the first speak, so TTFB includes the cold connect
        for s in SENTENCES:
            await session.speak(s)
        async with asyncio.timeout(20):
            async for ev in session.audio():
                if isinstance(ev, TtsAudio):
                    ttfb_ms = ttfb_ms or round((time.perf_counter() - t0) * 1000)
                    pcm_bytes += len(ev.pcm)
                elif isinstance(ev, TtsSegmentDone):
                    done += 1
                    if done == len(SENTENCES):
                        break
    finally:
        await session.close()
    assert pcm_bytes > 0, "no audio"
    assert done == len(SENTENCES), f"segments done: {done}"
    print(f"pcm_bytes={pcm_bytes} ttfb_ms={ttfb_ms} (includes cold connect) spent_inr={guard.spent_inr}")
    print("PASS check_tts")


asyncio.run(main())
