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

## Explicit recovery

- Failed or interrupted (`running`) tasks can be resumed only when the caller
  explicitly passes `resume=True`.
- Resumption skips steps whose completion checkpoints were persisted and
  validates that checkpoint IDs and dependencies match the stored plan.
- A process can stop after a handler performs an external side effect but
  before its completion checkpoint is saved. Therefore handlers must be
  idempotent before callers choose to resume; exactly-once side effects are
  not guaranteed.
- Resumption is never automatic. The caller is responsible for deciding
  whether repeating an uncertain in-flight step is safe.
- The execution record counts attempts and clears the prior failure metadata
  when a resumed run succeeds.

## Other safety boundaries

- Execution is sequential in this implementation; the existing parallel DAG
  executor remains a separate primitive.
- Step handlers must be trusted application code. Do not map untrusted task
  input directly to arbitrary imports, shell commands, or callables.
- The orchestrator's optional inference entry point remains protected by the
  free-only provider guard. No live provider is configured.

## Planned extensions

Autonomous intake, LLM-assisted planning, role dispatch, isolated execution
sandboxes, parallel persisted execution, multi-process coordination, quality
review, and approval-gated GitHub pull-request automation require separate
implementation and tests.
