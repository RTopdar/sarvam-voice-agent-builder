---
type: Data Model
title: Price model
description: Admin-editable INR price rows per model and unit, with effective date windows. Ledger rows will pin a price id.
resource: src/vap/models/price.py
tags: [models, price, cost]
status: stable
---

# Price model (table `price`)

## Purpose

Sarvam exposes no pricing API, so prices live in our table. Costs are therefore "computed", not billed figures.

## Fields

- `model_id`, `unit` (`PriceUnit`), `plan_tier`, `inr_per_unit` (Numeric 18,8), `effective_from`, `effective_to` (nullable), `source_note`.
- Unique on `(model_id, unit, plan_tier, effective_from)`.

Dated windows handle introductory pricing (`sarvam-105b*` ends 2026-12-31). Seed data: [seed_prices](/doc/feature/seed_prices.md). Service: [service_price](/doc/feature/service_price.md).
