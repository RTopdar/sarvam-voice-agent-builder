# Spike: Sarvam realtime STT (Task 2)

Run 2026-12-06 with `VAP_LIVE=1 uv run python scripts/spikes/stt_realtime.py --partials --endpointing --connect --billing --rate8k --stream-type` (modes were run as separate processes). Model `saaras:v4`, `sarvamai` 0.1.50, fixtures `en_account_16k.wav` (5.72 s) and `hi_greeting_16k.wav` (2.72 s). Total spend about INR 0.6 (guard cap INR 1.5 / 120 s audio per process).

## Facts from the SDK source

- `AsyncSarvamAI(...).speech_to_text_realtime_streaming.connect(language_code, model, stream_type, mode, endpointing, encoding, sample_rate, return_timestamps, threshold, prefix_padding_ms, silence_duration_ms, min_speech_duration_ms, prompt, keyterms)` is an async context manager; all params are URL query params on `wss://api.sarvam.ai/speech-to-text-realtime/ws`. The key goes in the `Api-Subscription-Key` header. `sample_rate` is a string, 8000 or 16000 only (other values close with 4000). Mono only.
- Socket methods: `send_realtime_audio_input(RealtimeAudioInput(audio=<base64 PCM>))`, `send_realtime_speech_start/speech_end/flush/end/ping/config_update`, `recv()`. `speech_start`, `speech_end` and `flush` are `endpointing=manual` only.
- Inbound events: `session.begin` (echoes config, `turn_detection` = endpointing), `vad.speech_start/end` (vad only), `transcript.partial`, `transcript.final` (`utterance_idx`, `text`, optional `language`), `error` (`code`, `is_fatal`), `session.end` (`total_duration_s`, `total_utterances`, `audio_duration_s` = billed quantity).
- `session.begin.config` defaults: `stream_type=balanced`, `silence_duration_ms=1000`, `threshold=0.3`, `min_speech_duration_ms=250`, `prefix_padding_ms=300`.
- Server closes after 60 s without audio: `error` `inactivity_timeout` (fatal, 408), close code 1008.

## Measurements

Gated audio = fixture plus 700 ms of zero PCM, sent as base64 in 32 ms chunks paced in real time. "eos" = the moment the last hangover chunk was sent.

| Item | Result |
|---|---|
| Partials (en, manual, balanced) | 51 partials for one utterance; 50 steps: 29 extend the previous text, 17 identical, 4 other (text is rewritten or shortened); the stream restarts from "My" once and trims at the end; the final is the clean text with digits ("My account number is 45729...") |
| First partial after speech onset | balanced 1034 to 1088 ms (6 runs); fast 528.7 ms |
| eos to final, manual | en 139.1 / 157.3 / 149.9 (8 kHz) / 147.6 (fast) / 176.6 (balanced) ms; hi 164.9 ms; warm socket, 3 utterances: 134.7, 120.9, 123.8 ms |
| eos to final, vad (gated audio) | en: no final within 3 s, then `flush` sent: still none within 6 s; hi: same. `vad.speech_start` fired; `vad.speech_end` never did |
| Connect (handshake) | 181.1, 140.2, 233.3, 244.5, 386.3 ms; p50 233.3 ms |
| One socket, 3 utterances with gaps of 5 s and 20 s | all 3 finals correct, no close; `session.end` total 35.76 s, 3 utterances, 10.26 s billed |
| Idle with no audio | closed at 60.2 s: `error` inactivity_timeout fatal 408, then close 1008, then `session.end` (audio_duration_s 0.0). `ping` as keepalive not measured |
| Billing: 2.72 s speech only | `audio_duration_s` 2.72 |
| Billing: 2.72 s speech + 3 s silence | `audio_duration_s` 5.72 (silence sent is billed) |
| Billing: en fixture + 700 ms hangover | 6.42 (5.72 + 0.70), in every en run |
| `sample_rate=8000` (fixture averaged pairs to 8 kHz) | final identical to the 16 kHz one; billed 6.42 s; eos to final 149.9 ms |

Sample events (text truncated):

```json
{"event": "session.begin", "config": {"model": "saaras:v4", "stream_type": "balanced", "turn_detection": "manual", "silence_duration_ms": 1000}}
{"event": "transcript.partial", "utterance_idx": 0, "text": "My account", "language": null}
{"event": "transcript.final", "utterance_idx": 0, "text": "My account number is 45729. I want to check my refund.", "language": null, "start_s": null, "end_s": null}
{"event": "error", "code": "inactivity_timeout", "is_fatal": true, "message": "No audio received for 60s.", "status_code": 408}
{"event": "session.end", "total_duration_s": 60.0, "total_utterances": 0, "audio_duration_s": 0.0}
```

## Not measured

Hindi partial shape beyond one utterance; vad with real (non-gated) continuous silence; `ping` keeping a socket open past 60 s; behaviour of `end` finalizing a pending vad utterance (session.end reported 1 utterance in the vad runs but no `transcript.final` arrived before it).
