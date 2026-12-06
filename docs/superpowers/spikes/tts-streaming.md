# Spike: Sarvam streaming TTS (Task 1)

Run 2026-12-06 with `VAP_LIVE=1 uv run python scripts/spikes/tts_stream.py` (and `... tts_stream.py switch`).
Model `bulbul:v4-flash`, persona `simran_en_customer` (en-IN), `aparna_hi_customer` (hi-IN), `sarvamai` 0.1.50.
Raw numbers are from the last full run; a first full run gave the same shape (connect 175 ms, TTFB p50 92 ms).

## Facts from the SDK source and docstrings

- `AsyncSarvamAI(...).text_to_speech_streaming.connect(model, send_completion_event)` is an async context manager that yields the socket. Both are URL query params: `wss://api.sarvam.ai/text-to-speech/ws?model=...&send_completion_event=true`. The key goes in the `Api-Subscription-Key` header. `send_completion_event` has no effect inside `config`.
- Socket methods: `configure(target_language_code, speaker, pitch, pace, loudness, speech_sample_rate, enable_preprocessing, output_audio_codec, output_audio_bitrate, min_buffer_size=50, max_chunk_length=150, dict_id, temperature)`, `convert(text)` (1 to 2500 chars, under 500 recommended), `flush()`, `ping()`, `recv()`.
- `config` must be the first message; `text` before it is an error. A new `config` flushes the buffer first, then applies. There is no cancel message.
- WebSocket `speech_sample_rate` is 8000, 16000, 22050 (default) or 24000; above 24000 gives a 400. Codecs: linear16, mulaw, alaw, opus, flac, aac, wav, mp3 (default mp3). `opus` needs 8000, 16000 or 24000.
- Server closes an idle connection after 60 s with an `error` 408 and a normal close. `ping` keeps it open and gets no reply.
- Response types (`recv()`): `audio` (`data.audio` base64, `data.content_type`), `event` (`data.event_type == "final"`), `error` (`data.message`, `data.code`).
- v4-flash speaker must be a persona id `<name>_<lang>_<style>`; the v3 default `shubh` is invalid.

## Measurements

| Item | Result |
|---|---|
| Output with `linear16` @ 24000 | `content_type: audio/pcm`, raw PCM16 (no RIFF header), 3 chunks per sentence, accepted with no error |
| Same 40-char sentence at 24000 vs 16000 | 93120 B vs 61600 B for 1.94 s vs 1.93 s of speech (about 48000 and 32000 B/s), so both rates are honoured |
| Connect (handshake only) | 175.1 ms and 167.3 ms (two full runs), 307.5 ms on the reconnect after a close |
| TTFB, `convert`+`flush` sent to first audio chunk, 5 sentences on one connection | 104.2, 107.9, 103.6, 104.4, 96.9 ms; p50 104.2 ms (first run p50 91.7 ms) |
| Full 40 to 49 char sentence synthesized | 222 to 309 ms to the last chunk |
| `final` event per flush (`send_completion_event=true`) | 5 of 5 sentences, arriving 0.2 to 0.3 ms after the last audio chunk |
| 5-char "Okay." with `convert` but no `flush` (`min_buffer_size=50`) | no message in 3 s |
| Same text then `flush()` | 2 audio chunks, first at 131.7 ms, then `final` |
| Second "Okay." with `flush()` on the warm socket | first audio 200.6 ms, `final` at 201.7 ms |
| Close mid-stream (284-char text, after 2 chunks at 144.6 ms) | `async with` exit took 93.6 ms |
| New connection after that close, to first audio of a 45-char sentence | 625.8 ms total (connect 307.5 + configure/convert + TTFB 106.6) |
| `configure()` to a valid second persona mid-connection | accepted, audio returned, no error |
| `configure()` to an invalid speaker mid-connection | server replied `error` "400: Speaker ... is not recognized" (so mid-connection config is parsed live), then closed the socket with a normal close (1000) |

Voice-switch limit: audio is non-deterministic even at `temperature=0.01` (two identical requests gave different hashes), so I could not prove the voice changed by comparing bytes. Same-text sentence lengths before and after the switch were equal (100800 B both).

Spend: about INR 3.5 in total for this task (fixtures 0.232, two full runs 1.31 each, three switch runs about 0.77), under the INR 6 cap; the 3000-char cap was never near (a full run sends about 900 chars).
