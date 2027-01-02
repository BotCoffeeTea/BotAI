"""Deterministic quality gates and adversarial finding aggregation."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Severity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(frozen=True, slots=True)
class Finding:
    id: str
    title: str
    severity: Severity
    source: str = "automated"
    path: str | None = None

    def __post_init__(self) -> None:
        for name in ("id", "title", "source"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"finding {name} must be a non-empty string")
        if not isinstance(self.severity, Severity):
            raise ValueError("finding severity must be a Severity")
        if self.path is not None and (
            not isinstance(self.path, str) or not self.path.strip()
        ):
            raise ValueError("finding path must be a non-empty string or None")


@dataclass(frozen=True, slots=True)
class QualityResult:
    passed: bool
    findings: tuple[Finding, ...]
    blocking: tuple[Finding, ...]


class QualityGate:
    """Fail closed on high/critical findings or failed required checks."""

    def __init__(self, *, block_on: tuple[Severity, ...] = (Severity.HIGH, Severity.CRITICAL)):
        if (
            not isinstance(block_on, tuple)
            or not block_on
            or not all(isinstance(item, Severity) for item in block_on)
        ):
            raise ValueError("block_on must be a non-empty tuple of Severity values")
        if len(set(block_on)) != len(block_on):
            raise ValueError("block_on severity values must be unique")
        self.block_on = frozenset(block_on)

    def evaluate(
        self, findings: tuple[Finding, ...], *, tests_passed: bool, security_scan_passed: bool
    ) -> QualityResult:
        if not isinstance(findings, tuple) or not all(
            isinstance(item, Finding) for item in findings
        ):
            raise ValueError("findings must be a tuple of Finding instances")
        if type(tests_passed) is not bool:
            raise ValueError("tests_passed must be a boolean")
        if type(security_scan_passed) is not bool:
            raise ValueError("security_scan_passed must be a boolean")
        if len({item.id for item in findings}) != len(findings):
            raise ValueError("finding IDs must be unique")
        blocking = tuple(item for item in findings if item.severity in self.block_on)
        if not tests_passed:
            blocking += (Finding("gate-tests", "Required tests failed", Severity.CRITICAL, "gate"),)
        if not security_scan_passed:
            blocking += (
                Finding("gate-security", "Security scan failed", Severity.CRITICAL, "gate"),
            )
        return QualityResult(not blocking, findings, blocking)
