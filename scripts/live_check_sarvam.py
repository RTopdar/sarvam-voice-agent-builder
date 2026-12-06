"""Opt-in live check that Sarvam accepts every config shape the API validates. See scripts/README.md.

Spends real quota: exactly 1 short streamed LLM call and 2 tiny TTS calls. Never prints the key.
Run: RUN_LIVE=1 SARVAM_API_KEY=... uv run python scripts/live_check_sarvam.py
"""

import asyncio
import os
import sys
from typing import Any

from langchain_sarvam import ChatSarvam
from pydantic import SecretStr
from sarvamai import AsyncSarvamAI

from vap.schemas.sarvam_config import ModelParams, VoiceConfig

LLM_MODEL = "sarvam-105b"  # reasoning model, so reasoning_effort is accepted
TTS_TEXT = "Hello."
# one case per validated speaker pattern
TTS_CASES: list[tuple[VoiceConfig, str]] = [
    (
        VoiceConfig(model="bulbul:v4-flash", speaker="simran_en_customer", pace=1.0, pitch=0.1, loudness=1.0),
        "v4",
    ),
    (VoiceConfig(model="bulbul:v3", speaker="shubh", pace=1.0), "v3"),
]


async def check_llm(key: SecretStr) -> bool:
    params = ModelParams(temperature=0.5, top_p=0.9, max_tokens=600, reasoning_effort="low")
    fields: dict[str, Any] = {
        "model_name": LLM_MODEL,
        "streaming": True,
        "sarvam_api_key": key,
        **params.model_dump(),
    }
    llm = ChatSarvam(**fields)
    text = ""
    async for chunk in llm.astream("Say hi in three words."):
        text += str(chunk.content)
    print(f"{'PASS' if text.strip() else 'FAIL'}  llm {LLM_MODEL} with all ModelParams ({len(text)} chars)")
    return bool(text.strip())


async def check_tts(key: SecretStr) -> bool:
    client = AsyncSarvamAI(api_subscription_key=key.get_secret_value())
    ok = True
    for voice, label in TTS_CASES:
        try:
            r = await client.text_to_speech.convert(
                text=TTS_TEXT,
                language_code="en-IN",
                model=voice.model,
                speaker=voice.speaker,  # type: ignore[arg-type]
                **voice.model_dump(exclude={"model", "speaker"}, exclude_none=True),
            )
            good = bool(r.audios)
        except Exception as exc:  # noqa: BLE001 - report the class, never the message (may echo request data)
            print(f"FAIL  tts {label} {voice.speaker}: {type(exc).__name__}")
            ok = False
            continue
        print(f"{'PASS' if good else 'FAIL'}  tts {label} {voice.speaker}")
        ok &= good
    return ok


async def main() -> int:
    if os.environ.get("RUN_LIVE") != "1":
        print("Set RUN_LIVE=1 to spend real Sarvam quota (1 LLM call, 2 TTS calls).")
        return 2
    raw = os.environ.get("SARVAM_API_KEY", "")
    if not raw:
        print("SARVAM_API_KEY is not set in the environment.")
        return 2
    key = SecretStr(raw)
    results = [await check_llm(key), await check_tts(key)]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
