---
type: Data Model
title: Base model mixin and shared enums
description: Shared id/timestamp mixin (uuid7 ids, UTC timestamps) and the StrEnum types used by all tables.
resource: src/vap/models/base.py, src/vap/models/enums.py
tags: [models, sqlmodel, uuid7, enums, timestamps]
status: stable
---

# Base model mixin and shared enums

## Purpose

`IdTimestamps` is the mixin inherited by every table that has a UUID id and timestamps. `enums.py` holds the `StrEnum` types referenced by the table models.

## IdTimestamps fields

| Field | Type | Default | Notes |
|---|---|---|---|
| `id` | `UUID` | `new_id()` (uuid7) | Primary key |
| `created_at` | tz-aware datetime | `utcnow()` | Set on insert |
| `updated_at` | tz-aware datetime | `utcnow()` | Also `onupdate=utcnow` at the SQL column level |

- `new_id()` wraps `uuid_utils.uuid7()` and converts it to a stdlib `UUID`. uuid7 is time-sortable. The comment in code says stdlib `uuid` has no v7 before Python 3.14.
- `utcnow()` returns `datetime.now(UTC)`.

## Enums

| Enum | Values |
|---|---|
| `ConnectorType` | `http`, `mcp`, `databricks` |
| `ConnectorStatus` | `active`, `error`, `disabled` |
| `MessageRole` | `user`, `assistant`, `tool`, `system` |
| `Channel` | `voice`, `text` |
| `RunStatus` | `running`, `succeeded`, `failed` |
| `TemplateKind` | prompt template kind (see [models_prompt_template](/doc/feature/models_prompt_template.md)) |
| `PriceUnit` | `token_in`, `token_cached`, `token_out`, `stt_second`, `tts_char` ([models_price](/doc/feature/models_price.md)) |
| `Stage` | `llm`, `stt`, `tts`, `eos` (end-of-speech delay), `e2e` (response gap), `greet` (greeting: session start to first audio byte) ([models_latency](/doc/feature/models_latency.md)) |
| `SampleSource` | `probe`, `live` ([models_latency](/doc/feature/models_latency.md)) |

`LinkType` and `CitationMode` no longer exist in `enums.py` (their tables were removed or are unused).

## Gotchas

- Inheriting `IdTimestamps` does not make a class a table. The subclass must also pass `table=True`.
- Enums are stored as SQL enum types. Migration `58fb6ce680eb` creates them with lowercase names (for example `citationmode`, `runstatus`).

## Related

- [User and auth models](/doc/feature/models_user_auth.md)
- [Agent models](/doc/feature/models_agent.md)
- [Connector models](/doc/feature/models_connector.md)
- [Conversation models](/doc/feature/models_conversation.md)
- [Citation model](/doc/feature/models_citation.md)

`TurnKind` is `greeting` or `caller`. `MessageRole` keeps `tool` and `system` in the Postgres type, but only `user` and `assistant` are stored.
