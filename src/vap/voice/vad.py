"""Silero VAD gate: forwards only pre-roll, speech and hangover so STT bills speech, not silence."""

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from math import ceil

from pysilero_vad import SileroVoiceActivityDetector

SpeechProb = Callable[[bytes], float]

# D-VAD-1: silero takes exactly 512 samples of 16 kHz int16 mono per call
FRAME_SAMPLES = 512
FRAME_BYTES = FRAME_SAMPLES * 2
SAMPLE_RATE = 16000
FRAME_MS = FRAME_SAMPLES * 1000 // SAMPLE_RATE


def silero_prob() -> SpeechProb:
    """A fresh detector per call: silero is stateful, so never share one between streams."""
    return SileroVoiceActivityDetector().process_chunk


@dataclass(frozen=True)
class VadConfig:
    threshold: float
    preroll_ms: int
    hangover_ms: int
    min_speech_ms: int
    sample_rate: int = SAMPLE_RATE


@dataclass(frozen=True)
class SpeechStarted:
    preroll: bytes
    at_ms: int


@dataclass(frozen=True)
class SpeechAudio:
    pcm: bytes


@dataclass(frozen=True)
class SpeechEnded:
    at_ms: int
    last_voice_ms: int


VadEvent = SpeechStarted | SpeechAudio | SpeechEnded


class VadGate:
    def __init__(self, config: VadConfig, prob: SpeechProb) -> None:
        if config.sample_rate != SAMPLE_RATE:
            raise ValueError(f"silero gate needs {SAMPLE_RATE} Hz audio, got {config.sample_rate}")
        self._cfg = config
        self._prob = prob
        self._min_frames = max(1, ceil(config.min_speech_ms / FRAME_MS))
        self._hangover_frames = max(1, ceil(config.hangover_ms / FRAME_MS))
        # the min-speech frames are held back too, so they land in the pre-roll
        self._ring: deque[bytes] = deque(maxlen=ceil(config.preroll_ms / FRAME_MS) + self._min_frames)
        self._pending = b""
        self._frame_no = 0
        self._voiced_run = 0
        self._silent_run = 0
        self._onset_ms = 0
        self._last_voice_ms = 0
        self.in_speech = False

    @property
    def speech_ms(self) -> int:
        return self._last_voice_ms - self._onset_ms if self.in_speech else 0

    def push(self, pcm: bytes) -> list[VadEvent]:
        self._pending += pcm
        events: list[VadEvent] = []
        while len(self._pending) >= FRAME_BYTES:
            frame, self._pending = self._pending[:FRAME_BYTES], self._pending[FRAME_BYTES:]
            events += self._frame(frame)
        return events

    def _frame(self, frame: bytes) -> list[VadEvent]:
        start_ms = self._frame_no * FRAME_MS
        end_ms = start_ms + FRAME_MS
        self._frame_no += 1
        voiced = self._prob(frame) >= self._cfg.threshold
        if self.in_speech:
            return self._in_speech(frame, voiced, end_ms)
        self._ring.append(frame)
        self._voiced_run = self._voiced_run + 1 if voiced else 0
        if self._voiced_run < self._min_frames:
            return []
        self.in_speech = True
        self._silent_run = 0
        self._onset_ms = end_ms - self._voiced_run * FRAME_MS
        self._last_voice_ms = end_ms
        preroll = b"".join(self._ring)
        self._ring.clear()
        return [SpeechStarted(preroll, self._onset_ms)]

    def _in_speech(self, frame: bytes, voiced: bool, end_ms: int) -> list[VadEvent]:
        events: list[VadEvent] = [SpeechAudio(frame)]
        if voiced:
            self._silent_run = 0
            self._last_voice_ms = end_ms
        else:
            self._silent_run += 1
        if self._silent_run >= self._hangover_frames:
            events.append(SpeechEnded(end_ms, self._last_voice_ms))
            self.in_speech = False
            self._voiced_run = 0
        return events
