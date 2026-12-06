---
type: Service
title: Latency probe
description: Measures time-to-first-token and total latency of Sarvam chat models with a streaming probe, one run at a time.
resource: src/vap/services/latency_probe.py
tags: [service, latency, probe, sarvam]
status: stable
---

# Latency probe

## Purpose

Admin-triggered measurement of chat model latency. Backs `POST /api/v1/admin/latency/probe` ([api_routes_admin](/doc/feature/api_routes_admin.md)).

## Behaviour

- `measure_stream` times a streamed reply: first token, first content, end. The clock is injectable for tests.
- Usage arrives on a trailing chunk by default (do not pass `stream_options`; the Sarvam SDK rejects it). Completion tokens at the cap count as a truncation signal, because `langchain_sarvam` drops `finish_reason` on streams.
- Calls run sequentially, since concurrency would distort timings. A process-wide lock allows one probe at a time, because each run spends real API quota.
- Failures are recorded as data points (class name only, no message).
- Probe constants (prompts, token cap 1024, timeouts) are in [core_constants](/doc/feature/core_constants.md).

Writes [LatencySample](/doc/feature/models_latency.md) rows.
