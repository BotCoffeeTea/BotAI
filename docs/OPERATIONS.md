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

The Phase 0 workflow runs on pushes to `Main` and `foundation/**`, pull requests targeting `Main`, and manual dispatch. It performs lint, policy validation, and tests.

## Current capability boundary

Phase 0 provides a validated foundation only. It does not yet execute agents, call language models, modify repositories autonomously, or create releases.
