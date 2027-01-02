# BotAI V3 — Architecture Reference

## Execution model

Typical application flow:

1. Application constructs a `Task` and an `ExecutionPlan` containing `PlanStep` objects.
2. Application submits task/plan to `Orchestrator`.
3. Orchestrator validates identifiers, dependencies and persisted state.
4. Scheduler selects runnable work. Default Orchestrator scheduler uses one worker unless a scheduler is injected.
5. Application-provided step handler performs the actual step work.
6. Orchestrator records task state/checkpoints through StateStore.
7. Optional agent dispatch uses AgentRegistry, AgentRuntime and a guarded provider.
8. Optional result persistence uses TaskAgentResultStore when configured and explicitly invoked.

The framework does not itself guarantee that every task step is an LLM call. A step handler is an application integration boundary.

## Component responsibilities

| Component | Responsibility | Important boundary |
|---|---|---|
| Models | Task, plan and step data contracts | Validate untrusted input |
| Orchestrator | Task lifecycle and step coordination | Does not magically provide an application handler |
| AgentRegistry | Catalogue and role configuration | Roles are disabled by default |
| AgentRuntime | Runs a selected role via provider | Needs enabled role and configured provider |
| Provider/Policy | Guard provider access and usage | Must stop at budget/quota boundary |
| Scheduler | Bounded worker scheduling | Inject explicitly for Orchestrator parallelism |
| ParallelExecutor | Separate parallel primitive | Not automatically invoked by Orchestrator |
| StateStore | Durable task state | JSON local persistence and locking |
| PersistentMemory | Append-only local memory | Not encrypted by default |
| ResultStore | Persist agent result records | Explicitly configure and call |
| WorkspaceManager | Per-task workspace | Not a secure sandbox by itself |
| CompetitionEngine | Rank candidate outputs | Conflict reporting is not auto-merge |
| Quality/Audit/Repair/Release | Quality and release primitives | Need application-supplied findings/integrations |
| EvolutionEvaluator | Compare candidate metrics | Does not edit or deploy |

## Agent catalogue

`agents/catalogue.json` defines 24 roles across six groups. Always inspect the current catalogue and schema before changing role definitions. Do not duplicate role IDs. Validate the catalogue against `schemas/agent.schema.json` and existing registry tests.

## Parallel execution

The budget/policy maximum is four workers, but that is a ceiling, not a guarantee of default parallelism. The Orchestrator default is one worker unless a Scheduler is injected. Keep DAG dependency constraints and avoid parallel execution of steps with shared mutable state or conflicting filesystem side effects.

## Persistence and recovery

StateStore and result persistence are separate concerns. A checkpoint records progress but does not make external side effects exactly-once. A resumed handler may be invoked again. Design external operations to be idempotent and document any at-least-once behavior.

PersistentMemory is a local JSONL store. Treat its contents as sensitive local data; do not put credentials in it. Do not claim encryption, cloud sync or multi-device replication unless implemented and tested.
