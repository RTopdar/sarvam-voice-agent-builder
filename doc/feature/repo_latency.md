---
type: Module
title: Latency repository
description: Pure DB queries for latency samples (recent samples read).
resource: src/vap/repositories/latency.py
tags: [repository, latency]
status: stable
---

# Latency repository

Pure SQL access for [LatencySample](/doc/feature/models_latency.md) (`recent_samples`). The row cap (`WINDOW_CAP`, 2000) applies per (model, stage, source) group via `row_number() OVER (PARTITION BY ...)`, so one busy group cannot push out another's samples. Aggregation happens in [service_latency](/doc/feature/service_latency.md).
