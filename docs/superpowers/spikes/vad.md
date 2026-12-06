# Silero VAD spike

`pysilero-vad==3.4.1` (D-VAD-1). `SileroVoiceActivityDetector().process_chunk(pcm)` takes exactly 512 samples (1024 bytes, 32 ms at 16 kHz int16 mono) and returns a speech probability. Stateful; use `reset()` or a new instance per stream.

| Measure | Value |
| --- | --- |
| Cost per frame | 0.058 ms (1000 frames, silence and speech alike) |
| `hi_greeting_16k.wav` | 73 of 85 frames at or above 0.5 |
| `en_account_16k.wav` | 138 of 178 frames at or above 0.5 |

The gate (`src/vap/voice/vad.py`) reframes any chunk size to 32 ms frames, keeps a ring of pre-roll plus min-speech frames, starts after 120 ms voiced, ends after 700 ms unvoiced, and forwards pre-roll, speech and hangover only (STT bills audio sent, D-STT-4).
