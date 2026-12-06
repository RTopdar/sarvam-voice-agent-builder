---
type: Module
title: Agent repository
description: Pure DB queries for agents and the orchestrator flag, including row locks for orchestrator switches.
resource: src/vap/repositories/agents.py
tags: [repository, agent, admin]
status: stable
---

# Agent repository

Pure SQL access for [Agent](/doc/feature/models_agent.md): list per app, get, active orchestrator lookup, slug existence check, and `lock_app` (row lock used when switching orchestrators). Rules live in [service_agent](/doc/feature/service_agent.md).
