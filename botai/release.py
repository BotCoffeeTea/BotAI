"""Fail-closed release and free-budget controls for BotAI."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BudgetDecision:
    allowed: bool
    reason: str


class FreeBudgetGuard:
    """Bound work to configured free usage; never authorize paid fallback."""

    def __init__(self, *, max_actions: int, max_minutes: int) -> None:
        if max_actions < 0 or max_minutes < 0:
            raise ValueError("budget limits must be non-negative")
        self.max_actions = max_actions
        self.max_minutes = max_minutes

    def evaluate(
        self,
        *,
        actions_used: int,
        minutes_used: int,
        free_quota_available: bool,
    ) -> BudgetDecision:
        if actions_used < 0 or minutes_used < 0:
            raise ValueError("usage values must be non-negative")
        if not free_quota_available:
            return BudgetDecision(False, "free quota unavailable; stop without paid fallback")
        if actions_used >= self.max_actions:
            return BudgetDecision(False, "free action budget exhausted")
        if minutes_used >= self.max_minutes:
            return BudgetDecision(False, "free runtime budget exhausted")
        return BudgetDecision(True, "within configured free budget")


@dataclass(frozen=True, slots=True)
class ReleaseDecision:
    allowed: bool
    reasons: tuple[str, ...]


class ReleaseGate:
    """Require every quality check and explicit human approval for release."""

    def evaluate(
        self,
        *,
        quality_passed: bool,
        tests_passed: bool,
        security_scan_passed: bool,
        human_approved: bool,
    ) -> ReleaseDecision:
        reasons: list[str] = []
        if not quality_passed:
            reasons.append("quality gate did not pass")
        if not tests_passed:
            reasons.append("required tests did not pass")
        if not security_scan_passed:
            reasons.append("security scan did not pass")
        if not human_approved:
            reasons.append("explicit human approval is required")
        return ReleaseDecision(not reasons, tuple(reasons))
