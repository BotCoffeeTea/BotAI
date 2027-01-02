# BotAI Implementation Playbook

## Change classification

Before coding, classify the task:

- Bug fix: reproduce, identify root cause, add regression test, fix.
- Feature: define API/behavior, validation, error handling, persistence implications, tests and docs.
- Refactor: preserve observable behavior and public contracts; add characterization tests first.
- Security: identify trust boundary, threat, abuse case, policy impact and fail-closed behavior.
- Performance: establish baseline, measure before/after and avoid unbounded resource growth.
- Provider integration: enforce free-only policy, bounded calls, no paid fallback and secret hygiene.
- Documentation: verify every claim against code, tests and current configuration.

## File ownership map

- Models/contracts: `botai/models.py`, `schemas/`, model tests.
- Orchestration/lifecycle: `botai/orchestrator.py`, `botai/scheduler.py`, orchestration tests.
- Agent roles: `agents/catalogue.json`, `schemas/agent.schema.json`, `botai/registry.py`.
- Provider/budget: `botai/provider.py`, `botai/policy.py`, `botai/provider_factory.py`, `botai/groq_provider.py`, provider tests and policies.
- State/memory/results: `botai/state.py`, `botai/memory.py`, `botai/result_store.py`, durability and interprocess tests.
- Quality/release: `botai/quality.py`, `botai/audit.py`, `botai/repair.py`, `botai/release.py`.
- CLI: `botai/__main__.py` and CLI tests.
- CI: `.github/workflows/phase-0-ci.yml`.

## Test strategy

For each change, select tests by risk:
- Data model: valid/invalid values, boundary values, serialization round-trip.
- Orchestrator: dependency order, invalid IDs, state transitions, checkpoint/resume, concurrent invocation.
- Scheduler: worker bounds, lifecycle, cancellation/failure behavior and cleanup.
- Provider: budget cap, quota exhaustion, paid fallback denial, retries, malformed response, transport failure and resource cleanup.
- Persistence: corrupt/partial records, atomicity, lock behavior, process interruption and symlink/path edge cases.
- Registry: duplicate IDs, missing fields, disabled roles and schema mismatch.
- Quality/release: invalid findings, threshold boundaries, failed gate and safe stop.
- CLI: valid command, invalid arguments, missing/corrupt state and nonzero exit.
- Docs: command correctness, relative links and claims aligned with code.

Do not add tests that merely restate implementation details without verifying an observable contract. Avoid broad brittle mocks when a small real object or temporary directory can be used.

## PR checklist

- [ ] Branch is not Main.
- [ ] Scope is minimal and related.
- [ ] Public API and persisted data compatibility considered.
- [ ] Input validation and failure paths covered.
- [ ] Tests added/updated.
- [ ] `ruff check .` passes.
- [ ] Full pytest suite passes.
- [ ] Workflow policy/build checks pass.
- [ ] Diff reviewed for accidental files, secrets and generated artifacts.
- [ ] README/docs updated where needed.
- [ ] PR body explains why, what, validation, risks and limitations.
- [ ] CI corresponds to exact latest HEAD SHA.
- [ ] No merge or deployment without explicit authorization.

## CI failure handling

1. Read the failed job and exact failing step.
2. Retrieve complete logs; identify the first actionable failure rather than the final summary alone.
3. Reproduce locally or with the narrowest deterministic test.
4. Fix root cause, not the assertion/log symptom.
5. Add a regression test when behavior was wrong.
6. Push a new commit to the same feature branch.
7. Verify a new CI run for the new SHA; old green CI does not validate a newer commit.
8. Report the exact SHA and workflow URL.

## Reporting template

Report:
- Scope and rationale.
- Files changed.
- Behavior before/after.
- Tests and commands run.
- CI status and exact commit SHA.
- Risks/known limitations.
- PR URL.
- Whether merge/deployment is awaiting approval.
