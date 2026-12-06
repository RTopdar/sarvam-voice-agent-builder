---
type: Module
title: Sarvam TTS voice catalog
description: Static speaker list per voice model with the languages each speaker supports, served to the agent editor.
resource: src/vap/core/sarvam_voices.py
tags: [core, voice, tts, sarvam, web]
status: stable
---

# Sarvam TTS voice catalog

Built at import time from the installed `sarvamai` SDK literals (`TextToSpeechSpeaker`, `TextToSpeechLanguage`) with no network call, so it tracks the SDK version.

Language rule (the SDK has no per-speaker language table, only the docstring that both models accept all 11 TTS languages):

- `bulbul:v4-flash`: languages come from the code in the speaker name `<name>_<code>_<style>`; `enhi` means English and Hindi.
- `bulbul:v3`: single-word speakers are multilingual, offered for all 11 TTS languages.

`GET /api/v1/admin/voices?model=<model>&language=<code>` ([admin_voices](/src/vap/api/v1/admin_voices.py), admin only) returns `[{speaker, label, languages, style}]`. Unknown model or language is a 422. `VoiceConfig` ([schemas_sarvam_config](/doc/feature/schemas_sarvam_config.md)) rejects a speaker that is not in the list for its model.

Web: the agent editor Speaker field is a dropdown (`voicesApi.ts`, `VoiceSection.tsx`) showing speakers for any chosen language, with the helper text "These are the speakers available for <language>". A saved speaker that no longer fits stays visible with a warning chip. Languages: [core_sarvam_langs](/doc/feature/core_sarvam_langs.md).
