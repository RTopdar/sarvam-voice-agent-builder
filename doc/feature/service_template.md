---
type: Service
title: Template service
description: Prompt template CRUD with unique names; edits never propagate to agents.
resource: src/vap/services/template_service.py
tags: [service, template, admin]
status: stable
---

# Template service

## Purpose

Admin CRUD for [PromptTemplate](/doc/feature/models_prompt_template.md) behind [admin API](/doc/feature/api_routes_admin.md). Storage is [repo_templates](/doc/feature/repo_templates.md).

## Behaviour

- `create_template` / `update_template` raise `TemplateNameTaken` on a duplicate name; `get_template` / `update` / `delete` raise `TemplateNotFound`.
- Delete leaves agents in place: their `source_template_id` becomes NULL and their copied text stays.
- Agents copy text at creation time; see [service_agent](/doc/feature/service_agent.md).
