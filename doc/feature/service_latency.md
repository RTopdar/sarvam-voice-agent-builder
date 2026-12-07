---
type: Service
title: Latency stats service
description: Nearest-rank percentiles and per-model stats and time series over recorded latency samples.
resource: src/vap/services/latency_service.py
tags: [service, latency, observability]
status: stable
---

# Latency stats service

## Purpose

Computes what the latency dashboard shows. Storage is [repo_latency](/doc/feature/repo_latency.md); samples come from [service_latency_probe](/doc/feature/service_latency_probe.md).

## Behaviour

- `percentile(values, q)` is nearest-rank, `q` in (0, 100]; returns `None` for empty input.
- `latency_stats` groups by model and stage. For the `e2e` (response gap) stage it also returns `first_turn` and `later_turns` (`n`, `p50`, `p90`, `p95` over ok samples; `null` for other stages). Samples without the flag (older rows, probes) count as later turns. `over_budget` is set when the later-turn p90 exceeds `response_gap_budget_ms` (config default 1000), so a slow first reply alone does not trip it. p90 is the headline metric, not the mean. Every row carries `budget_ms` so clients need not hardcode it.
- Greeting time is the `greet` stage and end-of-speech detection the `eos` stage, each its own group.
- Interrupted (barge-in) turns write no latency samples; they are counted per conversation as `interrupted_turns` ([api_conversations](/doc/feature/api_conversations.md)). If the first caller turn is interrupted, that conversation has no first-turn sample.
- `latency_series` returns per-day points for one model over `days`.
