"""Synthesize the two speech fixtures with Sarvam TTS REST. Opt-in: VAP_LIVE=1 (spends about INR 0.3)."""

import asyncio
import base64
import io
import sys
import wave
from decimal import Decimal
from pathlib import Path

from sarvamai import AsyncSarvamAI

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # run as a plain script
from scripts.live._guard import SpendGuard, require_live  # noqa: E402

OUT = Path("tests/fixtures/audio")
RATE = 16000
PAUSE_MS = 300
MAX_S = 6.0
# (file, language, speaker, text parts joined by ~300 ms silence)
FIXTURES = [
    (
        "en_account_16k.wav",
        "en-IN",
        "simran_en_customer",
        ["My account number is", "four five seven two nine.", "I want to check my refund."],
    ),
    ("hi_greeting_16k.wav", "hi-IN", "aparna_hi_customer", ["नमस्ते, मुझे अपने ऑर्डर के बारे में जानना है।"]),
]


def _pcm(wav_bytes: bytes) -> bytes:
    with wave.open(io.BytesIO(wav_bytes)) as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (RATE, 1, 2):
            raise ValueError("unexpected wav format")
        return w.readframes(w.getnframes())


async def main() -> None:
    client = AsyncSarvamAI(api_subscription_key=require_live("make_fixtures"))
    guard = SpendGuard(Decimal("1"), max_audio_s=0, max_tts_chars=400, max_llm_calls=0)
    silence = b"\x00\x00" * (RATE * PAUSE_MS // 1000)
    for name, lang, speaker, parts in FIXTURES:
        pcm: list[bytes] = []
        for part in parts:
            guard.charge_tts(len(part))
            resp = await client.text_to_speech.convert(
                text=part,
                language_code=lang,  # type: ignore[arg-type]
                speaker=speaker,  # type: ignore[arg-type]
                model="bulbul:v4-flash",
                speech_sample_rate=RATE,  # type: ignore[arg-type]
            )
            pcm.append(_pcm(base64.b64decode(resp.audios[0])))
        data = silence.join(pcm)
        seconds = len(data) / 2 / RATE
        if seconds > MAX_S:
            raise ValueError(f"{name} is {seconds:.2f}s")
        with wave.open(str(OUT / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(data)
        print(f"{name}: {seconds:.2f}s")  # noqa: T201
    print(f"spent INR {guard.spent_inr}")  # noqa: T201


asyncio.run(main())
