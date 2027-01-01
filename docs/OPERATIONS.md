# Operations

## Local checks

Requires Python 3.12 or newer.

```bash
python -m pip install -e ".[dev]"
ruff check .
python -m botai --check-policy
pytest
```

## Read-only task inspection

The CLI can inspect the local JSON state file without exposing task descriptions
or other payload content:

```bash
python -m botai --list-tasks --state-file .botai/state.json
python -m botai --task-id TASK_ID --state-file .botai/state.json
```

The default state path is `.botai/state.json`. Inspection is read-only; the CLI
does not execute, resume, retry, or mutate tasks.

## Read-only task-agent result inspection

The CLI lists stored result metadata and filters by record, task, role, or step:

```bash
python -m botai --list-agent-results --result-file .botai/results.jsonl
python -m botai --result-id RECORD_UUID
python -m botai --list-agent-results --result-task-id TASK_ID --result-limit 25
python -m botai --result-role-id ROLE_ID --result-step-id STEP_ID
```

The default result path is `.botai/results.jsonl`. Output is produced by the store's metadata-only inspection API and includes record IDs,
task/role/step identifiers, timestamps, and whether an idempotency key exists.
Generated response text is excluded from the returned metadata objects, and inspection
never modifies the store.
Inspection returns the newest 100 matching records by default; use
`--result-limit` to choose another positive limit. The storage API can omit
the limit to read all matching records. Malformed or invalid-UTF-8 records fail
closed with a CLI error.

## Policy-bound provider construction

Applications that explicitly enable Groq can use
`botai.provider_factory.build_groq_provider`. The factory validates the full
free-only policy and applies `ai.max_calls_per_run` to both the Groq adapter
and the outer per-run guard. It does not read environment variables, retrieve
secrets, or make a network call during construction.

The caller must supply the API key, model ID, and an explicit
`free_access_confirmed=True` attestation after checking the provider account's
current plan. This is an operator assertion, not an automatic provider-side
verification. Do not place API keys in source code, task state, or logs. The
request cap is per adapter instance and process; it is not a durable daily or
cross-run quota ledger.

## CI

The repository workflow runs on pushes to `Main` and `foundation/**`, pull
requests targeting `Main`, and manual dispatch. It performs lint, free-only
policy validation, and the automated test suite. The workflow uses GitHub-hosted
runners; GitHub Actions usage remains subject to the account's available quota
and platform limits.

## Current capability boundary

Phases 0–6 provide tested framework primitives, not a complete autonomous agent
service. There is currently no integrated live LLM provider, autonomous
request-to-plan runtime, automatic GitHub PR executor, or deployment engine.
Agent role definitions are disabled by default. Integrations must be added
behind the existing free-only, least-privilege, and human-approval policies.
The budget policy rejects nonzero automatic AI retries so failed calls cannot
silently multiply provider usage.

Persistent event memory is local JSONL storage and is not encrypted or
synchronized. Do not store credentials, secrets, or sensitive personal data in
event payloads.
