import wave
from collections.abc import Callable
from pathlib import Path

import pytest

from vap.voice.vad import (
    FRAME_BYTES,
    SpeechAudio,
    SpeechEnded,
    SpeechStarted,
    VadConfig,
    VadEvent,
    VadGate,
    silero_prob,
)

FRAME = bytes(FRAME_BYTES)
CFG = VadConfig(threshold=0.5, preroll_ms=400, hangover_ms=700, min_speech_ms=120)
FIXTURE = Path(__file__).parent / "fixtures" / "audio" / "hi_greeting_16k.wav"


def scripted(voiced: Callable[[int], bool]) -> Callable[[bytes], float]:
    calls = iter(range(10**6))
    return lambda _frame: 1.0 if voiced(next(calls)) else 0.0


def run(gate: VadGate, frames: int, chunk: int = FRAME_BYTES) -> list[VadEvent]:
    # distinct bytes per frame so forwarded audio can be compared
    pcm = b"".join(bytes([i % 251 + 1]) * FRAME_BYTES for i in range(frames))
    return [e for i in range(0, len(pcm), chunk) for e in gate.push(pcm[i : i + chunk])]


def kinds(events: list[VadEvent]) -> list[str]:
    return [type(e).__name__ for e in events if not isinstance(e, SpeechAudio)]


def test_silence_only_never_starts() -> None:
    assert run(VadGate(CFG, scripted(lambda i: False)), 100) == []


def test_start_includes_preroll_before_onset() -> None:
    events = run(VadGate(CFG, scripted(lambda i: 20 <= i < 40)), 80)
    start = next(e for e in events if isinstance(e, SpeechStarted))
    assert start.at_ms == 20 * 32
    assert len(start.preroll) >= (400 // 32 + 4) * FRAME_BYTES  # 400 ms before onset + the min-speech frames


def test_hangover_bridges_300ms_pause() -> None:
    voiced = lambda i: 10 <= i < 30 or 40 <= i < 60  # noqa: E731 (gap 10 frames = 320 ms)
    assert kinds(run(VadGate(CFG, scripted(voiced)), 120)) == ["SpeechStarted", "SpeechEnded"]


def test_pause_longer_than_hangover_splits() -> None:
    voiced = lambda i: 10 <= i < 30 or 70 <= i < 90  # noqa: E731
    events = run(VadGate(CFG, scripted(voiced)), 150)
    assert kinds(events) == ["SpeechStarted", "SpeechEnded"] * 2
    first_end = next(e for e in events if isinstance(e, SpeechEnded))
    assert first_end.last_voice_ms == 30 * 32


def test_reframes_arbitrary_chunk_sizes() -> None:
    voiced = lambda i: 20 <= i < 50  # noqa: E731
    small = run(VadGate(CFG, scripted(voiced)), 100, chunk=100)
    big = run(VadGate(CFG, scripted(voiced)), 100, chunk=4096)
    assert small == big and kinds(small) == ["SpeechStarted", "SpeechEnded"]


def test_forwarded_bytes_equal_preroll_speech_hangover() -> None:
    n = 100
    pcm = b"".join(bytes([i + 1]) * FRAME_BYTES for i in range(n))
    gate = VadGate(CFG, scripted(lambda i: 30 <= i < 50))
    events = gate.push(pcm)
    sent = b"".join(
        e.preroll if isinstance(e, SpeechStarted) else e.pcm for e in events if not isinstance(e, SpeechEnded)
    )
    onset, end = 30, 50 + 22  # 22 frames = 704 ms hangover
    first = onset - 13  # ceil(400 / 32) frames of preroll
    assert sent == pcm[first * FRAME_BYTES : end * FRAME_BYTES]


def test_blip_shorter_than_min_speech_ignored() -> None:
    assert run(VadGate(CFG, scripted(lambda i: 10 <= i < 13)), 60) == []


def test_in_speech_and_speech_ms_track_the_run() -> None:
    gate = VadGate(CFG, scripted(lambda i: 5 <= i < 25))
    run(gate, 20)
    assert gate.in_speech and gate.speech_ms == (20 - 5) * 32
    run(gate, 60)
    assert not gate.in_speech and gate.speech_ms == 0


def test_real_silero_detects_fixture_speech() -> None:
    with wave.open(str(FIXTURE)) as w:
        speech = w.readframes(w.getnframes())
    silence = bytes(2 * 16000)
    pcm = silence + speech + silence + silence
    first_loud = len(silence) // 2 + next(i for i, s in enumerate(memoryview(speech).cast("h")) if abs(s) > 500)
    gate = VadGate(CFG, silero_prob())
    events = [e for i in range(0, len(pcm), 4096) for e in gate.push(pcm[i : i + 4096])]
    assert kinds(events) == ["SpeechStarted", "SpeechEnded"]
    start = next(e for e in events if isinstance(e, SpeechStarted))
    assert abs(start.at_ms - first_loud / 16) <= 150


def test_gate_rejects_unsupported_rate() -> None:
    with pytest.raises(ValueError):
        VadGate(VadConfig(0.5, 400, 700, 120, sample_rate=8000), scripted(lambda i: False))
