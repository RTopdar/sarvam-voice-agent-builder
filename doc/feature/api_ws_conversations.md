---
type: Module
title: Voice WebSocket endpoint
description: /api/v1/ws/conversations - first-message auth, audio in, events and audio out, close codes and limits.
resource: src/vap/api/v1/ws_conversations.py
tags: [voice, websocket, auth]
status: stable
---

# Voice WebSocket endpoint

`/api/v1/ws/conversations` adapts `CallSession` to a socket. Flow: accept, wait `voice_auth_timeout_s` for `{"type":"auth","token","app_id"}` (a token in the query string is ignored), verify via `authenticate_access_token` (shared with `get_current_user`), `call_service.start_call` creates the user-scoped `Conversation`, then `CallSession.start()` sends `ready` and the greeting. Binary frames are 16 kHz PCM16 caller audio; server audio is binary, events are JSON text.

Client messages (parsed with `TypeAdapter(ClientMsg).validate_json`): `auth`, `auth.refresh` (same `sub` required, else `error auth_failed` and the old expiry stands), `end`. Unknown `type` gives `error unsupported`, malformed JSON `error bad_message`; the call stays open. `auth.expiring` is sent `auth_expiring_lead_s` before token `exp`; with no refresh the call closes 4401 at `exp`.

Close codes: 1000 end, 4400 first message not auth, 4401 bad/expired token or inactive user, 4403 app unknown/inactive/no active orchestrator (same `repositories.apps.orchestrator_owners` rule as `AppRead.ready`), 4408 auth timeout, 4413 frame over `voice_max_frame_bytes`, 4429 over `voice_max_concurrent_calls` or `voice_max_calls_per_user` (2), or caller audio more than `AUDIO_AHEAD_S` (3 s) ahead of the time since the call became ready, 4000 max duration, 4001 idle, 1011 internal error (an `error internal` event is sent first).

Providers come from `app.state.providers` (`providers_for(settings)` in the lifespan; `None` without a Sarvam key, calls then get an `error` event saying so and close 1011). The Silero model is loaded per call in a worker thread. `app.state.active_calls` and `app.state.user_calls` are per-process counters. Tokens and audio are never logged; `conversation_id` and `user_id` are bound to structlog by the handler.
