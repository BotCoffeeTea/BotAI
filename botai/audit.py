"""Structured, deterministic adversarial audit reports."""

from __future__ import annotations

from dataclasses import dataclass

from botai.quality import Finding, QualityGate, QualityResult


@dataclass(frozen=True, slots=True)
class AuditReport:
    subject: str
    result: QualityResult

    def __post_init__(self) -> None:
        if not isinstance(self.subject, str) or not self.subject.strip():
            raise ValueError("audit subject must be a non-empty string")

    @property
    def summary(self) -> str:
        status = "PASS" if self.result.passed else "BLOCKED"
        findings = len(self.result.findings)
        blockers = len(self.result.blocking)
        return f"{status}: {findings} finding(s), {blockers} blocker(s)"


class AdversarialAuditor:
    """Aggregate supplied review findings; does not claim to perform code scanning."""

    def __init__(self, gate: QualityGate | None = None) -> None:
        self.gate = gate or QualityGate()

    def audit(
        self,
        subject: str,
        findings: tuple[Finding, ...],
        *,
        tests_passed: bool,
        security_scan_passed: bool,
    ) -> AuditReport:
        return AuditReport(
            subject,
            self.gate.evaluate(
                findings, tests_passed=tests_passed, security_scan_passed=security_scan_passed
            ),
        )
