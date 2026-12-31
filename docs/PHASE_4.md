# Phase 4 — Adversarial Quality and Bounded Repair

## Delivered

- `QualityGate` blocks high/critical findings by default and fails closed when required tests or security checks fail.
- `AdversarialAuditor` turns externally supplied findings into a deterministic audit report.
- `BoundedRepairLoop` provides a capped repair callback with explicit stop reasons: passed, no improvement, or attempt limit reached.
- Tests cover blocking, non-blocking findings, duplicate IDs, audit summaries, repair success, no progress, and attempt limits.

## Safety and scope

These are orchestration primitives, not an autonomous code reviewer or security scanner. Findings and check outcomes must come from trusted test/scanner integrations. The repair callback is supplied by the caller; this phase does not grant agents repository write access, execute arbitrary generated code, modify secrets, or bypass approval. A passing result is not proof that software is vulnerability-free.

The default repair limit is two attempts. No paid inference or paid infrastructure is introduced.
