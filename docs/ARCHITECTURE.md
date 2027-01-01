# BotAI Architecture

BotAI V3 is designed as an autonomous multi-agent development system. Its initial architecture has eight logical components:

1. Master Orchestrator
2. Planning and Task Engine
3. Agent Registry
4. Parallel Workspace Engine
5. Competitive Solution Engine
6. Adversarial Quality Engine
7. CI/CD and Automation Engine
8. Persistent Memory and Continuous Evolution Engine

The 24 specialist agents are role definitions, not a promise of 24 concurrent model processes. The scheduler's initial concurrency ceiling is four tasks.

## Runtime capability and boundary

The orchestrator exposes guarded inference through `Orchestrator.run_inference()`. It also supports explicit task-step-scoped inference through `run_task_agent(task_id, role_id, step_id)` and a structured result path through `run_task_agent_result(...)`.

Task-agent results are represented by `TaskAgentResult`, validated by the Python model, and can be serialized to and reconstructed from strict dictionaries. The JSON contract is defined in `schemas/task-agent-result.schema.json`. Serialization returns an explicit snapshot; it does not persist the result automatically.

These APIs perform guarded model inference for a validated task, role, and step reference. They do not execute the task step, interpret model output as executable instructions, modify repository files, update task progress, create branches or pull requests, or deploy software. Those capabilities require separate implementation and safety gates.

Live inference remains opt-in. A provider must be explicitly supplied and pass the free-only quota guard. No provider is configured or contacted automatically, and no paid fallback is permitted. The 24 specialist roles remain definitions; the presence of a role does not mean it is automatically dispatched.

## Phase boundaries

- Phase 0: foundation, configuration, schemas, governance, and CI.
- Phase 1: orchestrator, planner, registry, scheduler, and state handling.
- Phase 2: 24 agent role contracts and controlled dispatch primitives.
- Phase 3: isolated parallel workspaces and solution comparison.
- Phase 4: adversarial review, quality gates, and bounded repair.
- Phase 5: controlled PR and release automation.
- Phase 6: persistent memory and safe evolution.

## Provider integration boundary

`botai.provider` supplies a provider-neutral adapter protocol and a fail-closed
free-quota guard. `Orchestrator.run_inference()` accepts requests only through
that guard and refuses inference when no guarded provider is injected. No live
provider is configured or contacted automatically. A concrete adapter must
verify free access and remaining quota on every request and must not use paid
fallback. See [Provider Adapter Contract](PROVIDER_ADAPTER.md).
