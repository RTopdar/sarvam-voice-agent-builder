---
type: Module
title: Agent schemas
description: Strict create, update and read payloads for agents, with sarvam-shaped model params and voice config.
resource: src/vap/schemas/agent.py
tags: [schema, agent, admin]
status: stable
---

# Agent schemas

`AgentCreate`, `AgentUpdate`, `OrchestratorSwitch`, `AgentRead` derive `StrictModel` ([schemas_user](/doc/feature/schemas_user.md) shows the base). Nested `model_params` and `voice` are validated by [schemas_sarvam_config](/doc/feature/schemas_sarvam_config.md).
