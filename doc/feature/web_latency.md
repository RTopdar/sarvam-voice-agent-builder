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
