# Phase 1 — Core Orchestrator

Phase 1 implements the first executable core without connecting any language model or granting GitHub write access.

## Components

- Task and execution-plan value objects with dependency validation.
- Agent role registry with capability-based selection.
- Bounded scheduler with a configurable worker ceiling.
- Atomic JSON state persistence.
- Orchestrator facade that validates role references and persists task/plan records.

## Deliberate limitations

- Agent roles are registry entries, not model-backed agents.
- Scheduler runs local callables only; it does not dispatch repository mutations.
- JSON state is intended for the initial single-runner foundation, not concurrent distributed writes.
- Provider adapters, the 24 role catalogue, parallel Git workspaces, PR automation, and long-term memory are later phases.

## Validation

The Phase 1 CI must pass lint, free-only policy validation, and all unit tests before this phase is considered complete.
