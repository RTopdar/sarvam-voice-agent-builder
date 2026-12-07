---
type: Incident
title: STT audio went unbilled when a turn never opened
description: STT audio went unbilled when a turn never opened.
status: resolved
resource: src/vap/runtime/call_session.py
tags: [voice, billing]
---

# INC-006: STT audio went unbilled when a turn never opened

Affects: [runtime_call_session](/doc/feature/runtime_call_session.md)

## Root cause

The session marked audio as billed before the turn row existed, and a barge-in during context loading cancelled the turn before opening it. At hang-up, audio was also dropped if no turn had reached `AudioStart`, and a dead STT could hold the call open for about a minute.

## Resolution method

Audio counts as billed through `TurnInput.on_open`; context load and row open run in one task that survives cancellation; the remainder falls back to the greeting's run; STT close is bounded.

## Final status

Resolved. If opening the row itself fails, the caller's line is still not stored.
