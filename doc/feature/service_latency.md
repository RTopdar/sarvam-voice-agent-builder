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
- `latency_stats` groups by model and stage. For the `e2e` (response gap) stage, `over_budget` is set when p90 exceeds `response_gap_budget_ms` (config default 1000). p90 is the headline metric, not the mean.
- `latency_series` returns per-day points for one model over `days`.
