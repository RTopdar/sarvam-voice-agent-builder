---
type: Module
title: Web call client library
description: Browser mic capture, PCM playback, call WebSocket, state machine and transcript reducer for voice calls.
resource: web/src/features/talk
tags: [web, voice, audio, websocket]
status: stable
---

# Web call client library

Pure TypeScript under `web/src/features/talk` (no UI yet). Wire shapes mirror [api_ws_conversations](/doc/feature/api_ws_conversations.md) and `runtime/events.py` (`callEvents.ts`; Decimal arrives as a string).

- `audio/capture.ts`: `getUserMedia` (echoCancellation, noiseSuppression, autoGainControl, mono) into an AudioWorklet (`capture-worklet.ts`, loaded via `?worker&url` so Vite emits plain JS). Blocks are averaged down to 16 kHz (`resample.ts`) and re-framed into exact 512-sample (32 ms) PCM16 frames. The mic is never routed to the speakers; nothing is recorded or stored.
- `audio/player.ts`: `PcmPlayer` schedules server linear16 chunks back to back (`ready.output_sample_rate`, 24 kHz); `stop()` silences every scheduled source at once.
- `callSocket.ts`: first-message `auth` (token never in the URL), `auth.expiring` answered with `auth.refresh` via `refreshAccessToken()` (single-flight, exported from `api/baseApi.ts`), binary frames dropped between `audio.stop` and the next `audio.start`.
- `callController.ts`: state `idle | connecting | live | ending | error`. Reconnects with exponential backoff (500 ms doubling, 4 attempts) only before `ready`; a drop mid-call becomes an `error` state, never a silent reconnect. Barge-in (`audio.stop` with `barge_in`) flushes the player. Messages are actionable for mic denied, no device, mic busy, unsupported browser, sign-in expired (`auth_failed` or close 4401), too many calls or too much audio (4429), and network.
- `transcriptReducer.ts`: partial replaces, final appends a caller line, agent deltas concatenate verbatim (whitespace kept) per `(turn_id, agent_id)`, handoff banner, `turn.done` attaches cost/latency/usage, barge-in marks the bubble interrupted.

Dev proxy forwards `/api` with `ws: true` (`web/vite.config.ts`).
