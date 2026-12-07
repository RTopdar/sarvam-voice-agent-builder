"""One whole call over a running server's WebSocket with real providers. VAP_LIVE=1, cap 30 s, INR 1.

Needs a server (BASE_URL, default :8000) and ADMIN_EMAIL/ADMIN_PASSWORD; SKIPs without them.
`run_call`/`ready_app` are also the `smoke.py --ws` step.
"""

import asyncio
import json
import os
import secrets
import sys
import wave
from decimal import Decimal
from pathlib import Path

import httpx
from websockets.asyncio.client import connect

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))  # run as a plain script
from scripts.live._guard import SpendGuard, require_live  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "audio" / "hi_greeting_16k.wav"
FRAME_BYTES = 1024  # 32 ms of 16 kHz PCM16
FRAME_S = 0.032
SILENCE_FRAMES = 35  # past the 700 ms VAD hangover
CALL_CAP_S = 30


def ready_app(client: httpx.Client, api: str) -> str:
    """Id of a ready app, creating a one-agent app when there is none."""
    apps = client.get(f"{api}/admin/apps").raise_for_status().json()
    if found := next((a["id"] for a in apps if a["ready"] and a["is_active"]), None):
        return found
    suffix = secrets.token_hex(3)
    body = {"name": f"Smoke WS {suffix}", "slug": f"smoke-ws-{suffix}"}
    app_id = client.post(f"{api}/admin/apps", json=body).raise_for_status().json()["id"]
    agent = {
        "name": "Front desk",
        "slug": f"front-{suffix}",
        "is_orchestrator": True,
        "instructions": "Answer in one short sentence.",
        "languages": ["en-IN", "hi-IN"],
        "voice": {"model": "bulbul:v4-flash", "speaker": "simran_en_customer"},
    }
    client.post(f"{api}/admin/apps/{app_id}/agents", json=agent).raise_for_status()
    return app_id


async def run_call(base: str, token: str, app_id: str) -> list[dict]:
    """Drive one call over the socket and return every JSON event received.

    Sequence: ready, greeting turn.done, fixture audio paced in real time, transcript.final, caller
    turn.done, then `end`. Silence after the audio lets the VAD close the caller's utterance.
    """
    url = base.replace("http", "ws", 1) + "/api/v1/ws/conversations"
    with wave.open(str(FIXTURE)) as w:
        pcm = w.readframes(w.getnframes())
    frames = [pcm[i : i + FRAME_BYTES] for i in range(0, len(pcm), FRAME_BYTES)]
    frames += [bytes(FRAME_BYTES)] * SILENCE_FRAMES
    events: list[dict] = []
    async with asyncio.timeout(CALL_CAP_S), connect(url) as ws:

        async def until(kind: str) -> None:
            while True:
                msg = await ws.recv()
                if isinstance(msg, str):
                    events.append(json.loads(msg))
                    if events[-1]["type"] == "error":
                        raise RuntimeError(f"server error: {events[-1]['code']}")
                    if events[-1]["type"] == kind:
                        return

        await ws.send(json.dumps({"type": "auth", "token": token, "app_id": app_id}))
        await until("ready")
        await until("turn.done")
        for frame in frames:
            await ws.send(frame)
            await asyncio.sleep(FRAME_S)  # real time, like a microphone
        await until("transcript.final")
        await until("turn.done")
        await ws.send(json.dumps({"type": "end"}))
    return events


def main() -> None:
    """Run one live call against a running server and print its latency and spend."""
    require_live("check_ws_call")
    base = os.environ.get("BASE_URL", "http://localhost:8000").rstrip("/")
    email, password = os.environ.get("ADMIN_EMAIL"), os.environ.get("ADMIN_PASSWORD")
    if not email or not password:
        print("SKIP check_ws_call: set ADMIN_EMAIL and ADMIN_PASSWORD")
        return
    # the server does the spending, so these are upper bounds charged up front for the whole call
    guard = SpendGuard(Decimal("1"), max_audio_s=8, max_tts_chars=300, max_llm_calls=4)
    guard.charge_stt(8)
    guard.charge_tts(300)
    guard.charge_llm(4)
    api = f"{base}/api/v1"
    with httpx.Client(timeout=30) as client:
        try:
            login = client.post(f"{api}/auth/login", data={"username": email, "password": password})
        except httpx.ConnectError:
            print(f"SKIP check_ws_call: no server at {base}")
            return
        token = login.raise_for_status().json()["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        app_id = ready_app(client, api)
    events = asyncio.run(run_call(base, token, app_id))
    final = next(e for e in events if e["type"] == "transcript.final")
    if final["text"] == "stub transcript":
        print("SKIP check_ws_call: the server runs stub providers")
        return
    done = [e for e in events if e["type"] == "turn.done"][-1]
    print(f"final={final['text']!r} latency={done['latency']} cost_inr={done['cost_inr']}")
    print(f"spent_inr={guard.spent_inr} (upper bound)")
    print("PASS check_ws_call")


if __name__ == "__main__":
    main()
