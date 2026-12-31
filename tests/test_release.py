"""Tests for free-budget and release safety gates."""

import pytest

from botai.release import FreeBudgetGuard, ReleaseGate


def test_budget_allows_work_within_free_limits() -> None:
    decision = FreeBudgetGuard(max_actions=10, max_minutes=30).evaluate(
        actions_used=2, minutes_used=5, free_quota_available=True
    )
    assert decision.allowed


@pytest.mark.parametrize(
    ("usage", "reason"),
    [
        ({"actions_used": 10, "minutes_used": 2, "free_quota_available": True},
         "free action budget exhausted"),
        ({"actions_used": 2, "minutes_used": 30, "free_quota_available": True},
         "free runtime budget exhausted"),
        ({"actions_used": 2, "minutes_used": 5, "free_quota_available": False},
         "free quota unavailable; stop without paid fallback"),
    ],
)
def test_budget_fails_closed(usage: dict[str, object], reason: str) -> None:
    decision = FreeBudgetGuard(max_actions=10, max_minutes=30).evaluate(**usage)
    assert not decision.allowed
    assert decision.reason == reason


def test_budget_rejects_negative_limits_and_usage() -> None:
    with pytest.raises(ValueError):
        FreeBudgetGuard(max_actions=-1, max_minutes=10)
    with pytest.raises(ValueError):
        FreeBudgetGuard(max_actions=10, max_minutes=10).evaluate(
            actions_used=-1, minutes_used=0, free_quota_available=True
        )


def test_release_requires_all_checks_and_human_approval() -> None:
    decision = ReleaseGate().evaluate(
        quality_passed=True,
        tests_passed=True,
        security_scan_passed=True,
        human_approved=True,
    )
    assert decision.allowed
    assert decision.reasons == ()


def test_release_blocks_failed_checks_and_missing_approval() -> None:
    decision = ReleaseGate().evaluate(
        quality_passed=False,
        tests_passed=False,
        security_scan_passed=True,
        human_approved=False,
    )
    assert not decision.allowed
    assert len(decision.reasons) == 3
    assert "explicit human approval is required" in decision.reasons
