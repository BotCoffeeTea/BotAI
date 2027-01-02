"""Validation tests for findings and quality-gate configuration."""

import pytest

from botai.quality import Finding, QualityGate, Severity


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("id", " ", "finding id and title must be non-empty"),
        ("title", "", "finding id and title must be non-empty"),
        ("source", " ", "finding source must be non-empty"),
    ],
)
def test_finding_rejects_empty_required_text(field, value, message):
    values = {
        "id": "finding-1",
        "title": "Potential issue",
        "severity": Severity.LOW,
        "source": "automated",
    }
    values[field] = value

    with pytest.raises(ValueError, match=message):
        Finding(**values)


def test_quality_gate_requires_at_least_one_blocking_severity():
    with pytest.raises(ValueError, match="at least one severity"):
        QualityGate(block_on=())


def test_quality_gate_blocks_when_security_scan_fails():
    result = QualityGate().evaluate(
        (),
        tests_passed=True,
        security_scan_passed=False,
    )

    assert not result.passed
    assert [finding.id for finding in result.blocking] == ["gate-security"]


def test_quality_gate_supports_custom_blocking_severities():
    finding = Finding("finding-1", "Minor issue", Severity.LOW)
    result = QualityGate(block_on=(Severity.LOW,)).evaluate(
        (finding,),
        tests_passed=True,
        security_scan_passed=True,
    )

    assert not result.passed
    assert result.blocking == (finding,)
