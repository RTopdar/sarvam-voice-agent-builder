---
type: Data Model
title: PromptTemplate model
description: Reusable instruction and tone text that admins copy into agents. Lives in the agent module, not its own file.
resource: src/vap/models/agent.py
tags: [models, template, admin]
status: stable
---

# PromptTemplate model (table `prompt_template`)

## Purpose

Shared text an admin can start an agent from. Visible to all admins, usable from any app.

## Fields

- `name` (unique), `kind` (`TemplateKind`, see [models_base_enums](/doc/feature/models_base_enums.md)), `body`, `description`.

## Behaviour

Using a template **copies** its text into the agent and records `Agent.source_template_id` (set to NULL if the template is deleted). Later template edits never change live agents. Managed by [service_template](/doc/feature/service_template.md).

Note: the spec names `models/prompt_template.py`, but the class is defined in `models/agent.py` (flagged in IMPLEMENTATION_PLAN).
