# Engineering Weaknesses and Risks

**Review date:** 2027-01-02  
**Scope:** repository inspection; items below are gaps or risks to validate, not claims of confirmed vulnerabilities.

## Priority 1 — Verification depth

1. **No coverage baseline.** CI does not measure line or branch coverage, so untested code paths are not visible in routine runs.
2. **No automated dependency audit.** The primary workflow does not run pip-audit or an equivalent dependency vulnerability check.
3. **No static type-check gate.** mypy or pyright is not part of the current dependency set or CI.
4. **No security-analysis gate.** Bandit/CodeQL and secret scanning are not configured in the primary workflow.

## Priority 2 — Runtime and operational boundaries

5. **Provider quota truth depends on adapter.** The guard validates the adapter's status object but cannot independently prove that provider-reported free-plan and quota values are accurate.
6. **Per-process quota accounting.** The documented inference cap is per adapter instance/process, not a durable cross-run or daily quota ledger.
7. **Local memory is not encrypted or synchronized.** JSONL event/result storage must not contain credentials, secrets, or sensitive personal data.
8. **Autonomous execution remains incomplete.** There is no integrated request-to-plan autonomous service, automatic GitHub PR executor, or deployment engine. Specialist role definitions do not imply active model agents.

## Priority 3 — CI maintenance and portability

9. **Action runtime maintenance.** The workflow currently uses actions/checkout@v4 and actions/setup-python@v5. Their compatibility and supported Node runtime should be reviewed against official action releases before changing pins.
10. **Single CI platform.** The primary workflow runs on ubuntu-latest only; Windows/macOS compatibility is not established.
11. **No performance budgets.** Scheduler, storage, and orchestration have no recorded benchmark thresholds.

## Risk handling

- Do not add paid services, billing, secrets, or broader permissions.
- Do not enable provider calls as part of CI.
- Do not add a gate that depends on external network availability unless it is deterministic and safely bounded.
- Introduce new checks in isolated PRs; measure runtime and avoid destabilizing the existing test suite.
- Reclassify an item only after a reproducible test or documented evidence confirms its status.
