---
type: Module
title: Sarvam supported languages
description: The frozen set of language codes the platform accepts for apps and agents.
resource: src/vap/core/sarvam_langs.py
tags: [core, language, sarvam]
status: stable
---

# Sarvam supported languages

`SUPPORTED_LANGUAGE_CODES`: `en-IN`, `hi-IN`, `bn-IN`, `ta-IN`, `te-IN`, `kn-IN`, `ml-IN`, `mr-IN`, `gu-IN`, `pa-IN`, `od-IN`, `as-IN`. `check_language` and the `SupportedLanguage` type validate agent `languages`, app `default_language` and user `preferred_language`. The UI picker is [web_apps](/doc/feature/web_apps.md).
