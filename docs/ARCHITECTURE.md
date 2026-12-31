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

The 24 specialist agents are role definitions, not a promise of 24 concurrent model processes. The scheduler's initial concurrency ceiling is four tasks. The orchestrator exposes a guarded inference entry point, but task-step execution and live agent dispatch are not yet implemented.

## Phase boundaries

- Phase 0: foundation, configuration, schemas, governance, and CI.
- Phase 1: orchestrator, planner, registry, scheduler, and state handling.
- Phase 2: 24 agent role contracts and dispatch.
- Phase 3: isolated parallel workspaces and solution comparison.
- Phase 4: adversarial review, quality gates, and bounded repair.
- Phase 5: controlled PR and release automation.
- Phase 6: persistent memory and safe evolution.

## Provider integration boundary

`botai.provider` supplies a provider-neutral adapter protocol and a fail-closed
free-quota guard. `Orchestrator.run_inference()` accepts requests only through
that guard and refuses inference when no guarded provider is injected. No live
provider is configured or contacted. A concrete adapter must verify free access
and remaining quota on every request and must not use paid fallback. See
[Provider Adapter Contract](PROVIDER_ADAPTER.md).
