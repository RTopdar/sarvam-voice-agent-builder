---
type: Module
title: Web templates feature
description: Admin page to create, edit and delete reusable prompt templates.
resource: web/src/features/templates
tags: [web, template, admin]
status: stable
---

# Web templates feature

`TemplatesPage` with `templatesApi.ts` and `templateSchema.ts`, against [api_routes_admin](/doc/feature/api_routes_admin.md) `/templates`. Templates are copied into agents on use ([service_template](/doc/feature/service_template.md)).

## UI (redesign)

`DataTable` with kind chips, icon edit and delete buttons, skeleton rows and a first-use empty state.
