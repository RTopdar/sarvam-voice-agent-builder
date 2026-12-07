"""Fixture + 2 s silence through real Silero and real STT, paced in real time. VAP_LIVE=1, cap 15 s."""

# ruff: noqa: S101

import asyncio
import sys
import wave
from decimal import Decimal
from pathlib import Path

from pydantic import SecretStr

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # run as a plain script
from scripts.live._guard import SpendGuard, require_live  # noqa: E402

from vap.voice.audio_in import AudioIn, Final, Partial, SttFailed  # noqa: E402
from vap.voice.protocols import SttConfig  # noqa: E402
from vap.voice.sarvam_stt import sarvam_stt_factory  # noqa: E402
from vap.voice.vad import FRAME_BYTES, FRAME_MS, VadConfig, VadGate, silero_prob  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[2] / "tests/fixtures/audio/en_account_16k.wav"
SILENCE_S = 2.0


async def main() -> None:
    """Real Silero VAD and real STT on the fixture, streamed at real-time pace through AudioIn."""
    key = require_live("check_audio_in")
    with wave.open(str(FIXTURE)) as w:
        # 2 s of silence after the speech: the gate needs it to close the utterance
        pcm = w.readframes(w.getnframes()) + bytes(int(SILENCE_S * 32000))
    total_ms = len(pcm) // 32  # 16 kHz, 16-bit mono: 32 bytes per millisecond
    guard = SpendGuard(Decimal("1"), max_audio_s=15, max_tts_chars=0, max_llm_calls=0)
    guard.charge_stt(total_ms / 1000)  # worst case: everything forwarded (the gate should forward less)

    gate = VadGate(VadConfig(0.5, 400, 700, 120), silero_prob())
    relay = AudioIn(gate, sarvam_stt_factory(SecretStr(key)), SttConfig("en-IN"))
    seen: list[object] = []
    done = asyncio.Event()

    async def listen() -> None:
        async for ev in relay.events():
            seen.append(ev)
            if isinstance(ev, Final | SttFailed):
                done.set()

    listener = asyncio.create_task(listen())
    for i in range(0, len(pcm) - FRAME_BYTES + 1, FRAME_BYTES):
        await relay.push(pcm[i : i + FRAME_BYTES])
        await asyncio.sleep(FRAME_MS / 1000)
    async with asyncio.timeout(10):
        await done.wait()
    billed = await relay.close()
    await listener
    finals = [e for e in seen if isinstance(e, Final)]
    assert len(finals) == 1 and "account" in finals[0].text.lower(), f"events: {seen}"
    # the silence tail must not be billed: STT should receive less than the whole file
    assert relay.forwarded_ms < total_ms, f"forwarded {relay.forwarded_ms} of {total_ms} ms"
    partials = sum(isinstance(e, Partial) for e in seen)
    print(
        f"final={finals[0].text!r} partials={partials} eos_to_final_ms={finals[0].eos_to_final_ms} "
        f"forwarded_ms={relay.forwarded_ms} total_ms={total_ms} billed_s={billed} spent_inr={guard.spent_inr}"
    )
    print("PASS check_audio_in")


asyncio.run(main())
