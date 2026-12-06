---
type: Module
title: Ledger service (cost computation)
description: Computes INR cost per stage from price rows and records pinned usage events.
resource: src/vap/services/ledger_service.py
tags: [service, ledger, cost, pricing]
status: stable
---

# Ledger service

- `Units` holds tokens, `audio_ms` and `chars`. `compute_cost(stage, units, prices)`: LLM is `(input - cached) * token_in + cached * token_cached + output * token_out` (reasoning is a subset of output and never added); STT is `audio_ms / 1000 * stt_second`; TTS is `chars * tts_char`. A missing required price gives `None`, never 0.
- `record_usage(session, settings, rec)` looks up active rows for today with `settings.sarvam_plan_tier` (model id mapped through `PRICE_MODEL_ID`), stores the pinned `price_ids` and cost, flushes without committing. Non-billable stages raise `ValueError`.
- `sum_cost(events)` is `None` if any event is unpriced.
- STT is estimated from audio sent (D-STT-4).

## Related

- [Ledger models](/doc/feature/models_ledger.md)
- [Price service](/doc/feature/service_price.md)
