"""Phase 4 quality, audit, and bounded repair tests."""

import pytest

from botai.audit import AdversarialAuditor, AuditReport
from botai.quality import Finding, QualityGate, Severity
from botai.repair import BoundedRepairLoop


def test_quality_gate_blocks_high_and_critical_findings() -> None:
    result = QualityGate().evaluate(
        (Finding("f1", "Potential injection", Severity.HIGH),),
        tests_passed=True,
        security_scan_passed=True,
    )
    assert not result.passed
    assert result.blocking[0].id == "f1"


def test_quality_gate_fails_closed_when_required_check_fails() -> None:
    result = QualityGate().evaluate((), tests_passed=False, security_scan_passed=True)
    assert not result.passed
    assert result.blocking[0].id == "gate-tests"


def test_quality_gate_allows_non_blocking_findings() -> None:
    result = QualityGate().evaluate(
        (Finding("f1", "Minor style issue", Severity.LOW),),
        tests_passed=True,
        security_scan_passed=True,
    )
    assert result.passed


def test_duplicate_finding_ids_are_rejected() -> None:
    finding = Finding("same", "Issue", Severity.LOW)
    with pytest.raises(ValueError, match="unique"):
        QualityGate().evaluate((finding, finding), tests_passed=True, security_scan_passed=True)


def test_adversarial_auditor_produces_blocked_report() -> None:
    report = AdversarialAuditor().audit(
        "change-set",
        (Finding("sec-1", "Unsafe input", Severity.CRITICAL, "red-team"),),
        tests_passed=True,
        security_scan_passed=True,
    )
    assert not report.result.passed
    assert report.summary.startswith("BLOCKED:")


@pytest.mark.parametrize("subject", [None, 1, "", "   "])
def test_audit_report_rejects_invalid_subject(subject) -> None:
    result = QualityGate().evaluate(
        (), tests_passed=True, security_scan_passed=True
    )

    with pytest.raises(ValueError, match="audit subject"):
        AuditReport(subject, result)


def test_repair_loop_stops_when_gate_passes() -> None:
    state = {"passed": False}
    result = BoundedRepairLoop(3).run(
        lambda: state["passed"],
        lambda attempt: state.update(passed=True) is None,
    )
    assert result.passed
    assert result.attempts == 1
    assert result.stop_reason == "quality_gate_passed"


def test_repair_loop_stops_when_no_improvement() -> None:
    result = BoundedRepairLoop(5).run(lambda: False, lambda attempt: False)
    assert not result.passed
    assert result.attempts == 1
    assert result.stop_reason == "no_improvement"


def test_repair_loop_obeys_attempt_limit() -> None:
    result = BoundedRepairLoop(2).run(lambda: False, lambda attempt: True)
    assert not result.passed
    assert result.attempts == 2
    assert result.stop_reason == "attempt_limit_reached"


def test_repair_loop_rejects_negative_attempt_limit() -> None:
    with pytest.raises(ValueError, match="cannot be negative"):
        BoundedRepairLoop(-1)


def test_zero_attempts_does_not_call_repair() -> None:
    def unexpected_repair(attempt: int) -> bool:
        pytest.fail("unexpected repair")

    result = BoundedRepairLoop(0).run(lambda: False, unexpected_repair)
    assert result.stop_reason == "attempt_limit_reached"
    assert result.attempts == 0
