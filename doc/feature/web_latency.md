---
type: Module
title: Web latency feature
description: Latency dashboard with per-model stats table, time-to-first-token chart, and a probe dialog that triggers measurements.
resource: web/src/features/latency
tags: [web, latency, observability, admin]
status: stable
---

# Web latency feature

- `LatencyPage`: stats table (`LatencyTable`) and TTFT chart (`TtftChart`). `ProbeDialog` starts a probe and shows the saved result; the dialog can be closed while a probe runs.
- `latencyApi.ts` uses one latency endpoint for stats and series ([api_routes_admin](/doc/feature/api_routes_admin.md)).
- Backend: [service_latency](/doc/feature/service_latency.md), [service_latency_probe](/doc/feature/service_latency_probe.md).

## UI (redesign)

Toolbar with Source, Stage and a 1/7/30 day toggle; `StatCard` row with separate "First reply" and "Later replies" gap p90 ("No data yet" when null; only later replies can be over budget: error border, "Over budget" text, `data-over-budget`); TTFT chart uses validated chart colours, a dashed budget line (default 1000 ms, mirrored from backend config) and a "Show as table" toggle.
