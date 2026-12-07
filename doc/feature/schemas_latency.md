---
type: Module
title: Latency schemas
description: Response payloads for latency stats, time series and probe requests.
resource: src/vap/schemas/latency.py
tags: [schema, latency]
status: stable
---

# Latency schemas

`LatencySampleCreate` (internal), `ProbeRequest`, and `LatencyStats` / `LatencyPoint` responses. `LatencyStats.first_turn` and `.later_turns` are `GapStats` (`n`, `p50`, `p90`, `p95`), set for `e2e` only. Produced by [service_latency](/doc/feature/service_latency.md).
