---
type: Bundle Index
title: Voice Agent Platform incident index
description: OKF bundle indexing all reported bugs/incidents. Source of truth for "has this happened before."
status: stable
---

# Voice Agent Platform — Incident Bundle

| ID | Summary | Status | Doc |
|----|---------|--------|-----|
| INC-001 | DB retry on repository reads rolled back flushed rows mid-transaction | resolved | [INC-001](/doc/bug/incidents/INC-001-db-retry-rolled-back-flushed-rows.md) |
| INC-002 | End-of-speech (`eos`) latency sample never recorded on real calls | resolved | [INC-002](/doc/bug/incidents/INC-002-eos-latency-never-recorded.md) |
| INC-003 | Dead TTS socket reported as a successful turn | resolved | [INC-003](/doc/bug/incidents/INC-003-tts-failure-reported-as-success.md) |
| INC-004 | Web agent editor rejected valid Sarvam speakers | resolved | [INC-004](/doc/bug/incidents/INC-004-web-speaker-regex-rejected-valid-speakers.md) |
| INC-005 | Caller name could reach Langfuse on non-English calls | resolved | [INC-005](/doc/bug/incidents/INC-005-caller-name-in-langfuse-on-non-english-calls.md) |
| INC-006 | STT audio went unbilled when a turn never opened | resolved | [INC-006](/doc/bug/incidents/INC-006-stt-audio-unbilled-when-turn-never-opened.md) |

## Related

- [doc/index.md](/doc/index.md) — index of indexes for both `doc/` bundles
- [doc/feature/index.md](/doc/feature/index.md) — architecture bundle (feature side of `doc/`)
