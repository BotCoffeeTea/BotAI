"""Runtime input validation tests for quality gates."""

import pytest

from botai.quality import Finding, QualityGate, Severity


@pytest.mark.parametrize("block_on", [None, [], [Severity.HIGH], (), (None,), ("high",)])
def test_quality_gate_rejects_invalid_blocking_severities(block_on: object) -> None:
    with pytest.raises(ValueError, match="block_on"):
        QualityGate(block_on=block_on)  # type: ignore[arg-type]


def test_quality_gate_rejects_duplicate_blocking_severities() -> None:
    with pytest.raises(ValueError, match="unique"):
        QualityGate(block_on=(Severity.HIGH, Severity.HIGH))


@pytest.mark.parametrize("findings", [None, [], [Finding("f1", "Issue", Severity.LOW)], (None,)])
def test_quality_gate_rejects_invalid_finding_collections(findings: object) -> None:
    with pytest.raises(ValueError, match="tuple of Finding"):
        QualityGate().evaluate(
            findings, tests_passed=True, security_scan_passed=True  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("value", [None, 0, 1, "yes"])
def test_quality_gate_requires_boolean_test_result(value: object) -> None:
    with pytest.raises(ValueError, match="tests_passed"):
        QualityGate().evaluate((), tests_passed=value, security_scan_passed=True)  # type: ignore[arg-type]


@pytest.mark.parametrize("value", [None, 0, 1, "yes"])
def test_quality_gate_requires_boolean_security_result(value: object) -> None:
    with pytest.raises(ValueError, match="security_scan_passed"):
        QualityGate().evaluate((), tests_passed=True, security_scan_passed=value)  # type: ignore[arg-type]
