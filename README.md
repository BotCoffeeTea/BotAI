# BotAI — Autonomous Multi-Agent Development System

**BotAI V3** is a staged, governance-first framework for autonomous software development using specialist agent roles and GitHub-native automation.

## Current status

**Phase 0 — Foundation & Governance.** This phase establishes the Python package, configuration, JSON contracts, safety and budget policies, documentation, and CI quality gates. It does not yet run autonomous agents or call an AI model.

## Design commitments

- 24 specialist agent roles across six domains; role count does not imply 24 concurrent model processes.
- Full-autonomous target with bounded execution; initial concurrency ceiling is four tasks.
- Free-only operation: no paid service, billing activation, larger paid runner, or paid AI fallback.
- Stop when a verified free provider quota is exhausted.
- Feature branches and pull requests; no agent writes to the default branch.
- Human approval for secret, billing, permission, and destructive production changes.

## Repository layout

- `botai/`: minimal Python package and policy enforcement.
- `config/`: system configuration.
- `policies/`: budget, permission, and quality-gate policies.
- `schemas/`: JSON contracts for tasks, agents, plans, results, and audit events.
- `docs/`: architecture, security, budget, operations, and execution design.
- `.github/workflows/`: Phase 0 CI.

## Run checks

Requires Python 3.12+.

```bash
python -m pip install -e ".[dev]"
ruff check .
python -m botai --check-policy
pytest
```

See [Architecture](docs/ARCHITECTURE.md), [Security](docs/SECURITY_MODEL.md), and [Operations](docs/OPERATIONS.md).
