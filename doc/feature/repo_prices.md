---
type: Module
title: Price repository
description: Pure DB queries for price rows, including the active-window lookup.
resource: src/vap/repositories/prices.py
tags: [repository, price, cost]
status: stable
---

# Price repository

Pure SQL access for [Price](/doc/feature/models_price.md): get, get by key, list, and `active_rows` for a model, tier and date. Rules live in [service_price](/doc/feature/service_price.md).
