---
type: Module
title: Audio-in relay
description: VAD-gated caller audio to Sarvam STT with lazy connect, ordered buffering and one reconnect per utterance.
resource: src/vap/voice/audio_in.py
tags: [voice, stt, vad]
status: stable
---

# Audio-in relay

`AudioIn(vad, stt_factory, cfg, clock)` takes raw PCM through `push()`. Only audio the `VadGate` lets through (pre-roll, speech, hangover) reaches the STT session, so Sarvam bills speech, not silence (D-STT-4). `push()` never waits on the network: a worker task connects lazily on speech start (D-STT-3), sends the utterance buffer in order, and marks the utterance with `begin_utterance`/`end_utterance` (manual endpointing, D-STT-2). The socket stays warm; a closed session is replaced on the next speech.

Events from `events()`: `SpeechBegan`, `SpeechFinished`, `Partial`, `Final` (with `eos_to_final_ms`, measured from sending that utterance's end marker, tracked per utterance id so a final that arrives after the next speech started is still timed correctly; `None` if no end marker was sent for that id), `SttFailed`. Empty finals are dropped.

- Disconnect mid-utterance: reconnect once and resend the whole buffered utterance (both sends count in `forwarded_ms`); a second failure emits `SttFailed`.
- `forwarded_ms` is the audio actually sent, the STT billing unit. `close()` returns billed seconds from Sarvam. Live check: billed 6.24 s equals forwarded 6240 ms.
- The buffer holds caller audio only until the final arrives, is never logged or persisted.
- `close()` ends a still-open speech itself (the gate has no end-of-stream flush). `abort()` is for a `close()` that timed out: it cancels the tasks without waiting for the provider.
- Limit: one utterance buffers at most `MAX_UTTERANCE_BYTES` (60 s); later speech is dropped from it and `stt_utterance_truncated` is logged.
- Limit: a stale final arriving after a new speech started does not clear the new buffer, but is still emitted.

## Related
- [Voice providers](/doc/feature/voice_providers.md)
