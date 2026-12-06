---
type: Module
title: Web prices feature
description: Admin price table page to view, add and edit INR price rows, with precision guards on decimal input.
resource: web/src/features/prices
tags: [web, price, cost, admin]
status: stable
---

# Web prices feature

- `PricesPage` lists rows (`PriceRow`) and adds new ones (`AddPriceForm`). Validation in `priceSchema.ts` guards decimal precision (commit a8de3fe).
- Uses `pricesApi.ts` against [api_routes_admin](/doc/feature/api_routes_admin.md) `/prices`. Backend: [service_price](/doc/feature/service_price.md).

## UI (redesign)

One table grouped by Language models, Speech to text and Text to speech, human unit in a muted column, edit icon revealed on row hover or focus, Add price in a dialog, empty and loading states.
