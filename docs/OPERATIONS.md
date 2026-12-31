# Operations

## Local checks

Requires Python 3.12 or newer.

```bash
python -m pip install -e ".[dev]"
ruff check .
python -m botai --check-policy
pytest
```

## CI

The repository workflow runs on pushes to `Main` and `foundation/**`, pull requests targeting `Main`, and manual dispatch. It performs lint, free-only policy validation, and the automated test suite. The workflow uses GitHub-hosted runners; GitHub Actions usage remains subject to the account's available quota and platform limits.

## Current capability boundary

Phases 0–6 provide tested framework primitives, not a complete autonomous agent service. There is currently no integrated LLM provider adapter, autonomous request-to-plan runtime, automatic GitHub PR executor, or deployment engine. Agent role definitions are disabled by default. Integrations must be added behind the existing free-only, least-privilege, and human-approval policies.

Persistent event memory is local JSONL storage and is not encrypted or synchronized. Do not store credentials, secrets, or sensitive personal data in event payloads.
