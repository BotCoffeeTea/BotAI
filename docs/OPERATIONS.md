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
