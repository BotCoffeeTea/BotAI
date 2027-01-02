# Stack Profile

**Repository:** BotCoffeeTea/BotAI  
**Product:** BotAI V3 / 3.0.0  
**Default branch:** `Main`  
**Profile date:** 2027-01-02  
**Profile basis:** repository tree and current source/configuration at the profile date.

## Language and runtime

- Primary language: Python.
- Minimum runtime: Python 3.12 (`requires-python = ">=3.12"`).
- CI runtime: Python 3.12 on `ubuntu-latest`.
- Build backend: setuptools (minimum 77.0.0).
- Package: `botai`.

## Dependencies and quality tools

- Runtime dependencies: none declared.
- Development dependencies: pytest 8.x and Ruff 0.x (version ranges in `pyproject.toml`).
- Test runner: pytest.
- Lint/import checks: Ruff rules E, F, I, B, UP.
- Static typing: mypy is not currently configured in project dependencies or CI.
- Security scanning: Bandit and pip-audit are not currently configured in the primary CI workflow.
- Coverage measurement: not currently configured in the primary CI workflow.

## Architecture

- Deterministic orchestration and planning primitives.
- Validated specialist-role catalogue (24 roles across six domains); roles are disabled by default.
- Bounded scheduler and isolated workspace primitives.
- Candidate comparison, quality gates, bounded repair, and release controls.
- Provider-neutral adapter with fail-closed free-only inference guard.
- Local JSONL event/result storage and state persistence.
- CLI policy validation and read-only task/result inspection.

## CI/CD

Workflow: `.github/workflows/phase-0-ci.yml`

Current stages:
1. Checkout.
2. Set up Python 3.12.
3. Install editable package and development tools.
4. Build a wheel and verify SPDX license metadata and bundled LICENSE.
5. Run Ruff.
6. Validate governance policies.
7. Run pytest.

Workflow triggers: push to `Main`, `foundation/**`, and `maintenance/**`; pull requests targeting `Main`; manual dispatch.

## Governance and operating constraints

- Free-only operation; no paid fallback.
- Inference is opt-in and requires an explicitly supplied guarded provider.
- Provider quota exhaustion fails closed.
- No automatic secrets, billing, permission, or destructive production changes.
- Agents must use feature branches and pull requests.
- GitHub-hosted runner usage remains subject to account quota and platform limits.

## Capability boundary

The repository implements framework primitives, not a fully autonomous software-development service. It does not currently provide autonomous arbitrary-request interpretation, automatic dispatch of 24 independent model agents, automatic GitHub PR execution, or software deployment. Provider account status and quota are not automatically verified by the repository itself; provider adapters must supply truthful status, and the Groq factory requires an explicit operator attestation.
