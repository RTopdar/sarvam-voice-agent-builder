"""Real Sarvam STT on the English fixture via sarvam_stt_factory. VAP_LIVE=1, cap 15 s of audio."""

# ruff: noqa: S101

import asyncio
import sys
import wave
from decimal import Decimal
from pathlib import Path

from pydantic import SecretStr

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # run as a plain script
from scripts.live._guard import SpendGuard, require_live  # noqa: E402

from vap.voice.protocols import SttClosed, SttConfig, SttFinal, SttPartial  # noqa: E402
from vap.voice.sarvam_stt import sarvam_stt_factory  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[2] / "tests/fixtures/audio/en_account_16k.wav"
CHUNK = 1024  # 32 ms at 16 kHz
HANGOVER_S = 0.7


async def main() -> None:
    """Drive the Sarvam STT session directly: stream the fixture, send the hangover, end the utterance."""
    key = require_live("check_stt")
    with wave.open(str(FIXTURE)) as w:
        pcm = w.readframes(w.getnframes())
    seconds = len(pcm) / 32000 + HANGOVER_S
    guard = SpendGuard(Decimal("1"), max_audio_s=15, max_tts_chars=0, max_llm_calls=0)
    guard.charge_stt(seconds)

    # manual endpointing: this script, not the server, decides the speech is over (D-STT-2)
    session = await sarvam_stt_factory(SecretStr(key))(SttConfig("en-IN"))
    partials = 0
    final: SttFinal | None = None
    billed: float | None = None

    async def listen() -> None:
        nonlocal partials, final, billed
        async for ev in session.events():
            if isinstance(ev, SttPartial):
                partials += 1
            elif isinstance(ev, SttFinal):
                final = ev
                await session.close()  # finalised: ask for session.end (billed seconds)
            elif isinstance(ev, SttClosed):
                billed = ev.billed_audio_s
                return

    try:
        listener = asyncio.create_task(listen())
        await session.begin_utterance()
        for i in range(0, len(pcm), CHUNK * 2):
            await session.send_audio(pcm[i : i + CHUNK * 2])
            await asyncio.sleep(0.032)
        # the 700 ms hangover of silence, as the VAD would send it (D-STT-2), then end the utterance
        await session.send_audio(bytes(int(HANGOVER_S * 32000)))
        await session.end_utterance()
        async with asyncio.timeout(15):
            await listener
    finally:
        await session.close()
    assert final is not None and "account" in final.text.lower(), f"final: {final}"
    assert partials >= 1, "no partial arrived"
    print(f"final={final.text!r} partials={partials} billed_s={billed} spent_inr={guard.spent_inr}")
    print("PASS check_stt")


asyncio.run(main())
