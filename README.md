# BotAI — Autonomous Multi-Agent Development System

**BotAI V3** is a governance-first framework for building an autonomous, GitHub-native multi-agent software development system.

## Implementation status

**Foundation phases 0–6 are implemented and merged.** The repository provides deterministic orchestration primitives, task and agent-role models, bounded parallel execution, isolated local workspaces, candidate comparison, quality/release gates, local JSONL event memory, evidence-based evolution recommendations, and a guarded single-agent runtime.

The orchestrator can invoke one explicitly enabled role through the free-only provider guard when an application supplies a configured provider. No provider is configured automatically, and live inference remains opt-in. BotAI does not yet autonomously interpret arbitrary requests, dispatch 24 independent model agents, create GitHub branches or pull requests by itself, or deploy software. The 24 specialist roles are validated definitions and are disabled by default.

## Design commitments

- 24 specialist role definitions across six domains; role count does not imply 24 concurrent model processes.
- Bounded execution with an initial maximum of four parallel tasks.
- Free-only operation: no paid services, billing activation, larger paid runners, or paid AI fallback.
- Stop when verified free-provider quota is exhausted.
- Feature branches and pull requests; no agent writes directly to the default branch.
- Human approval for secret, billing, permission, and destructive production changes.
- Evolution produces recommendations only; it does not modify production configuration or deploy.

## Repository layout

- `botai/`: orchestration, guarded single-agent runtime, state, workspace, quality, release, memory, and evolution primitives.
- `agents/`: specialist role catalogue.
- `config/`: system configuration.
- `policies/`: budget, permission, and quality-gate policies.
- `schemas/`: JSON contracts.
- `docs/`: architecture, security, operations, phase documentation, and [task-agent result inspection](docs/RESULT_INSPECTION.md).
- `.github/workflows/`: CI quality gates.

## Run checks

Requires Python 3.12+.

```bash
python -m pip install -e ".[dev]"
ruff check .
python -m botai --check-policy
pytest
```

See [Architecture](docs/ARCHITECTURE.md), [Security](docs/SECURITY_MODEL.md), [Operations](docs/OPERATIONS.md), and the [Free Provider Evaluation](docs/FREE_PROVIDER_EVALUATION.md).
