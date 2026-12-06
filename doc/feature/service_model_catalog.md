---
type: Service
title: Model catalog
description: Fetches Sarvam's public model list with a TTL cache and single-flight refresh, filters chat models that support tools, and joins prices.
resource: src/vap/services/model_catalog.py
tags: [service, models, sarvam, cache]
status: stable
---

# Model catalog

## Purpose

Source for the model picker. Backs [admin_models](/doc/feature/api_routes_admin.md).

## Behaviour

- Fetches `GET https://api.sarvam.ai/v2/models` (no auth required). Payload is parsed strictly by `_parse`; malformed data raises `CatalogUnavailable`.
- Keeps `type = chat` with `supports_tools`. Provisioned and beta flags, context length and reasoning options are kept.
- TTL cache with a lock; a waiter that queues behind a refresh reuses its result instead of re-fetching.
- Joins [active prices](/doc/feature/service_price.md) by model id. A missing price is shown as "price unknown", never hidden.
- Warnings per model come from `_warnings`.

Schema: [schemas_models_catalog](/doc/feature/schemas_models_catalog.md).
