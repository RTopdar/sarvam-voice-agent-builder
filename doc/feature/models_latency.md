---
type: Data Model
title: LatencySample model
description: One measured latency sample per model call or probe, used for p50/p90/p95 stats.
resource: src/vap/models/latency.py
tags: [models, latency, observability]
status: stable
---

# LatencySample model (table `latency_sample`)

## Purpose

Raw measurements behind the latency dashboard. Stats are computed on read by [service_latency](/doc/feature/service_latency.md).

## Fields

- `stage` (`Stage`), `model_id`, `source` (`SampleSource`), `first_token_ms`, `ttft_ms`, `total_ms`, `output_tokens`, `tokens_per_s`, `ok`, `error` (class name only), `conversation_id` (nullable, set on live samples), `first_turn` (nullable; set on live `e2e` samples: true for the conversation's first caller turn, the greeting does not count; migration `e5f7a9b1c3d4`).
- Indexes on `(model_id, created_at)` and `created_at`.
- Postgres enum types are named `latency_stage` and `latency_source`.

Written by [service_latency_probe](/doc/feature/service_latency_probe.md). Exposed via the [admin API](/doc/feature/api_routes_admin.md).
