# Phase 3 — Parallel & Competitive Development

## Delivered

- Dependency-aware DAG execution in bounded parallel layers.
- One isolated local workspace directory per validated task identifier.
- Deterministic candidate ranking with test and security eligibility gates.
- Shared-file conflict reporting to support later reconciliation.

## Safety and limits

- Parallel execution defaults to a maximum of four workers and rejects invalid limits.
- A failed step stops the current layer and propagates its exception; dependent layers do not start.
- Candidate selection never accepts a candidate that failed tests or has security findings.
- Conflict reporting identifies shared paths; it does not automatically merge source changes.
- Workspaces are local directories only. Git branch creation, remote pushes, pull requests, and autonomous code generation are not implemented by this phase.
- No model inference, paid provider, secrets access, or default-branch write permission is introduced.
