# Task-Agent Result Persistence — Design Proposal

## Status

Proposed design only. This document does not enable persistence or change runtime behavior.

## Context

`TaskAgentResult` currently validates one task-step inference result and supports strict dictionary serialization. The orchestrator returns the result to its caller but does not persist it. BotAI already has two distinct persistence primitives:

- `StateStore`: crash-safe replacement of the task execution state JSON document.
- `PersistentMemory`: append-only local JSONL records for orchestration events.

Task-agent outputs are historical records, not task execution checkpoints. They should not be inserted into the task execution state document by default.

## Goals

1. Make result persistence an explicit caller-selected operation.
2. Preserve the existing inference and string-returning APIs.
3. Keep result history append-only and independently readable.
4. Validate every stored record against a versioned contract.
5. Avoid duplicate writes on retry where a caller supplies the same idempotency key.
6. Keep storage local and free; introduce no hosted database, paid service, or network dependency.

## Non-goals

- Automatically persist every inference response.
- Execute task steps or interpret model output as commands.
- Synchronize result history between devices or machines.
- Store prompts, credentials, provider secrets, or arbitrary execution artifacts.
- Claim encryption, tamper-proof audit, or multi-process transactional guarantees from plain JSONL.

## Proposed API boundary

Add a dedicated result-store abstraction rather than coupling the orchestrator directly to a file format:

- `TaskAgentResultStore.append(result, *, idempotency_key=None)`
- `TaskAgentResultStore.list(task_id=None, role_id=None, step_id=None)`

The first implementation should be a local append-only JSONL store. Persistence is invoked explicitly by the caller or through a separately named opt-in orchestrator method. Existing `run_task_agent_result(...)` remains inference-only and must not write implicitly.

The store should accept only a validated `TaskAgentResult` instance. It should not accept unvalidated dictionaries as its primary write interface.

## Record envelope

Keep the current result schema unchanged. Wrap it in a storage envelope with:

- `schema_version`: integer, initially `1`
- `record_id`: unique identifier for the stored record
- `idempotency_key`: optional caller-provided stable key
- `stored_at`: timezone-aware UTC timestamp
- `result`: exact `TaskAgentResult.to_dict()` payload

The envelope schema must reject unknown fields. The embedded result must continue to satisfy `schemas/task-agent-result.schema.json`. A future schema change must use an explicit version and migration/read-compatibility policy rather than silently changing version 1.

## Reliability and duplicate handling

- Encode the complete envelope before opening the file so invalid values cannot leave a partial record.
- Append exactly one newline-terminated JSON object per record.
- On read, reject malformed JSON, duplicate object keys, unsupported schema versions, invalid timestamps, invalid result payloads, and invalid UTF-8 with a line-numbered error.
- When an idempotency key is supplied, repeated append calls with the same key and identical result should return the existing record; the same key with different result content must raise a conflict error.
- The first implementation may scan the file to enforce idempotency. Document the cost as linear in record count. Do not claim safe concurrent multi-process deduplication until locking or a transactional backend is implemented.
- A crash during a final append may leave a truncated final line. Reads must fail closed and report the damaged line; automatic destructive repair is out of scope.

## Privacy and retention

Result text is model output and must be treated as untrusted, potentially sensitive content. Persistence is opt-in. Callers are responsible for excluding secrets and sensitive personal data before storage; do not imply that generic redaction can guarantee safety.

- Never store API keys, credentials, environment variables, or hidden prompts.
- Do not include provider request headers or authentication metadata.
- Keep storage local and outside source control by default (for example, under the ignored `.botai/` runtime directory).
- Document that plain JSONL is not encrypted.
- Deletion and retention controls should be designed before the store is used for long-lived production data.

## Test requirements before implementation

1. Append and read back one valid result with exact field preservation.
2. Reject non-`TaskAgentResult` inputs and malformed envelope fields.
3. Reject invalid JSON, duplicate keys, invalid UTF-8, unsupported schema versions, and naive timestamps.
4. Verify idempotent repeat writes and conflicting reuse of an idempotency key.
5. Verify a missing file reads as an empty collection.
6. Verify the existing inference-only API does not create a result-store file.
7. Verify the store does not modify task status, completed steps, or execution attempts.
8. Verify no provider calls or paid fallback are introduced by persistence.

## Implementation sequence

1. Approve this contract and decide the default runtime path and retention policy.
2. Add the envelope schema and focused store tests.
3. Implement the local JSONL store behind a small interface.
4. Add explicit opt-in wiring without changing existing method defaults.
5. Update operations and security documentation.
6. Run lint, policy validation, and the complete test suite before merging.

## Decision required before runtime implementation

The design intentionally leaves the default retention period and the exact caller-facing opt-in method undecided. These must be settled before implementation; no implicit persistence should be introduced.
