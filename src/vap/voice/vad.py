"""Silero VAD gate: forwards only pre-roll, speech and hangover so STT bills speech, not silence.

Where it sits: between the caller's audio and STT (audio_in.py). It decides when speech starts and
ends; everything else downstream trusts those decisions. Timestamps are in ms from the first frame.
"""

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from math import ceil

from pysilero_vad import SileroVoiceActivityDetector

# maps one 32 ms frame of PCM16 to a speech probability between 0 and 1
SpeechProb = Callable[[bytes], float]

# D-VAD-1: silero takes exactly 512 samples of 16 kHz int16 mono per call
FRAME_SAMPLES = 512
FRAME_BYTES = FRAME_SAMPLES * 2
SAMPLE_RATE = 16000
FRAME_MS = FRAME_SAMPLES * 1000 // SAMPLE_RATE


def silero_prob() -> SpeechProb:
    """A fresh Silero detector's frame scorer. Silero is stateful, so never share one between streams."""
    return SileroVoiceActivityDetector().process_chunk


@dataclass(frozen=True)
class VadConfig:
    """Gate tuning. The values in D-VAD-2 are threshold 0.5, pre-roll 400, hangover 700, min speech 120 ms."""

    threshold: float
    preroll_ms: int  # audio kept from just before speech, so the first word is not clipped
    hangover_ms: int  # silence tolerated before speech is declared over (matches the STT endpointing)
    min_speech_ms: int  # voiced audio needed before speech counts, so a click is not speech
    sample_rate: int = SAMPLE_RATE


@dataclass(frozen=True)
class SpeechStarted:
    """Speech began. `preroll` is the held audio to send first; `at_ms` is the first voiced frame."""

    preroll: bytes
    at_ms: int


@dataclass(frozen=True)
class SpeechAudio:
    """One frame of audio inside a speech run (including the hangover frames)."""

    pcm: bytes


@dataclass(frozen=True)
class SpeechEnded:
    """Speech is over. `at_ms` is when the hangover ended; `last_voice_ms` ends the last voiced frame."""

    at_ms: int
    last_voice_ms: int


VadEvent = SpeechStarted | SpeechAudio | SpeechEnded


class VadGate:
    """Turns a PCM stream into speech start, audio and speech end events, one 32 ms frame at a time."""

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
        """Length of the current speech run up to its last voiced frame; 0 when not in speech."""
        return self._last_voice_ms - self._onset_ms if self.in_speech else 0

    def push(self, pcm: bytes) -> list[VadEvent]:
        """Add PCM of any length; returns events for every whole frame it completed."""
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
        # onset is the first voiced frame of the run, not the frame that finally met min_speech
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
            # the hangover frames were already sent as SpeechAudio, so the speech audio ends here
            events.append(SpeechEnded(end_ms, self._last_voice_ms))
            self.in_speech = False
            self._voiced_run = 0
        return events
