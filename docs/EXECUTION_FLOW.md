# Execution Flow

The current framework implements a bounded, explicit task-execution primitive.
It does not yet provide autonomous task intake, automatic planning, or live
specialist-agent dispatch.

## Implemented path

1. Application code creates a validated `Task` and dependency-checked
   `ExecutionPlan`.
2. `Orchestrator.enqueue()` validates referenced agent role IDs and persists
   the task, plan, and empty execution record.
3. Trusted application code passes an explicit step handler to
   `Orchestrator.execute_task()`. Task data cannot name or load Python
   functions.
4. The orchestrator selects steps whose dependencies have completed and runs
   them sequentially.
5. After each successful step, the completed step ID is persisted. On failure,
   the task is marked failed and the error type is recorded without persisting
   the exception message.
6. A successful plan marks the task completed.

## Recovery and safety boundaries

- Execution is sequential in this first implementation; the existing parallel
  DAG executor remains a separate primitive.
- A failed task is not automatically retried. Handlers may have external side
  effects, so callers must decide whether a retry is safe.
- A process interruption can leave a task marked running. Automatic crash
  recovery and exactly-once side-effect guarantees are not implemented.
- Step handlers must be trusted application code. Do not map untrusted task
  input directly to arbitrary imports, shell commands, or callables.
- The orchestrator's optional inference entry point remains protected by the
  free-only provider guard. No live provider is configured.

## Planned extensions

Autonomous intake, LLM-assisted planning, role dispatch, isolated execution
sandboxes, parallel persisted execution, recovery, quality review, and
approval-gated GitHub pull-request automation require separate implementation
and tests.
