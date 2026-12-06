---
type: Module
title: Price seed
description: Initial INR price rows for Sarvam chat, STT and TTS models, taken from the Sarvam pricing page on 2026-12-06 (ex-GST).
resource: src/vap/seed/prices.py
tags: [seed, price, cost]
status: stable
---

# Price seed

`SEED_PRICES` (`SeedPrice` entries, built by `_chat` and `_row` helpers) cover `token_in`, `token_cached`, `token_out`, `stt_second` and `tts_char` per plan tier. `seed_prices(session)` skips rows whose key already exists at `SEED_EFFECTIVE_FROM` (2026-12-06) and returns the count inserted. Source: the spec appendix A, "from docs.sarvam.ai pricing page, 2026-12-06". Prices are ex-GST and editable in the [price admin](/doc/feature/service_price.md). Introductory `sarvam-105b*` pricing ends 2026-12-31 (dated row).

Run via [cli_admin_commands](/doc/feature/cli_admin_commands.md).
