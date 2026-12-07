---
type: Incident
title: Caller name could reach Langfuse on non-English calls
description: Caller name could reach Langfuse on non-English calls.
status: resolved
resource: src/vap/runtime/tracing.py
tags: [voice, privacy, tracing]
---

# INC-005: Caller name could reach Langfuse on non-English calls

Affects: [runtime_pipeline](/doc/feature/runtime_pipeline.md)

## Root cause

`CallTracer` redacted only the literal stored name. Speech recognition and the model write it in native script (or another romanisation), which the pattern cannot match.

## Resolution method

Text is traced only for `en-*` calls and only when it has no non-Latin letters; otherwise `[N chars]` is sent.

## Final status

Resolved for new traces. Traces already in Langfuse are not scrubbed. Found in review; existing traces were not checked.
