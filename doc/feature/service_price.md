---
type: Service
title: Price service
description: CRUD and active-window lookup for price rows, with conflict classification.
resource: src/vap/services/price_service.py
tags: [service, price, cost, admin]
status: stable
---

# Price service

## Purpose

Admin price management behind [admin API](/doc/feature/api_routes_admin.md). Storage is [repo_prices](/doc/feature/repo_prices.md).

## Behaviour

- `create_price` raises `PriceKeyTaken` on a duplicate key. `update_price` raises `InvalidPriceWindow` for an inverted window and `PriceNotFound` for an unknown id.
- `active_price_rows(...)` returns the winning `Price` row per unit (so a ledger can pin ids); `active_prices(...)` is built on it and returns the latest window per key, ordered by `effective_from` ascending, so later rows overwrite earlier ones.
- Used by [model_catalog](/doc/feature/service_model_catalog.md) to join prices onto model options.

Rows are the [Price model](/doc/feature/models_price.md).
