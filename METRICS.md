# Baseline Metrics

**Baseline date:** 2027-01-02  
**Repository:** BotCoffeeTea/BotAI  
**Baseline branch:** `Main`  
**Baseline commit before PR #125:** `17d40d9fb61785e80ccd9a1a4457091f77acd7ef`

## Verified CI baseline

The latest recorded successful Main CI before PR #125 was run #351.

| Metric | Baseline |
|---|---:|
| Python | 3.12.16 |
| pytest | 8.4.2 |
| Tests passed | 500 |
| Test failures | 0 |
| Test duration | 12.02 s |
| Ruff reported errors | 0 |
| Governance policy validation | Passed |

Source run: https://github.com/BotCoffeeTea/BotAI/actions/runs/53173043894

## CI capabilities

The workflow validates package installation, wheel build and license metadata, Ruff lint, governance policy, and pytest. The new wheel metadata check introduced in PR #125 passed on both the PR head and push CI before merge.

## Not yet measured

The following are explicitly **unknown**, not zero:

- Line and branch coverage.
- Static type-checking results.
- Cyclomatic complexity and duplication.
- Runtime/memory performance benchmarks.
- Dependency vulnerability audit results.
- Secret scanning and CodeQL results.
- Cold-install and cross-platform compatibility beyond the current CI environment.

## Measurement rules

- Record the exact commit SHA and workflow URL for every measurement.
- Compare equivalent environments and commands.
- Do not claim an improvement without a reproducible before/after result.
- Do not infer coverage, security, or performance from a passing test suite.
- Update this file only when new measurements are actually collected.
