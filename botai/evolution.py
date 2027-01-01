"""Evidence-based, human-controlled continuous evolution decisions."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum


class Direction(StrEnum):
    HIGHER = "higher"
    LOWER = "lower"


@dataclass(frozen=True, slots=True)
class Metric:
    name: str
    value: float
    direction: Direction = Direction.HIGHER

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("metric name must be a non-empty string")
        if (
            isinstance(self.value, bool)
            or not isinstance(self.value, (int, float))
            or not math.isfinite(self.value)
        ):
            raise ValueError("metric value must be a finite number")
        if not isinstance(self.direction, Direction):
            raise ValueError("metric direction must be a Direction")


@dataclass(frozen=True, slots=True)
class EvolutionDecision:
    recommended: bool
    improvement: float
    reasons: tuple[str, ...]

    def __post_init__(self) -> None:
        if type(self.recommended) is not bool:
            raise ValueError("recommended must be a boolean")
        if (
            isinstance(self.improvement, bool)
            or not isinstance(self.improvement, (int, float))
            or not math.isfinite(self.improvement)
        ):
            raise ValueError("improvement must be a finite number")
        if (
            not isinstance(self.reasons, tuple)
            or not self.reasons
            or any(not isinstance(reason, str) or not reason.strip() for reason in self.reasons)
        ):
            raise ValueError("reasons must be a non-empty tuple of non-empty strings")


class EvolutionEvaluator:
    """Compare candidate metrics with a baseline; never deploy or mutate config."""

    def evaluate(
        self,
        baseline: Metric,
        candidate: Metric,
        *,
        checks_passed: bool,
        minimum_improvement: float = 0.0,
    ) -> EvolutionDecision:
        if not isinstance(baseline, Metric) or not isinstance(candidate, Metric):
            raise ValueError("baseline and candidate must be Metric instances")
        if type(checks_passed) is not bool:
            raise ValueError("checks_passed must be a boolean")
        if baseline.name != candidate.name:
            raise ValueError("baseline and candidate metric names must match")
        if baseline.direction != candidate.direction:
            raise ValueError("baseline and candidate metric directions must match")
        if (
            isinstance(minimum_improvement, bool)
            or not isinstance(minimum_improvement, (int, float))
            or not math.isfinite(minimum_improvement)
            or minimum_improvement < 0
        ):
            raise ValueError("minimum_improvement must be a finite non-negative number")

        delta = candidate.value - baseline.value
        improvement = delta if baseline.direction is Direction.HIGHER else -delta
        if not math.isfinite(improvement):
            raise ValueError("computed improvement must be finite")

        reasons: list[str] = []
        if not checks_passed:
            reasons.append("candidate validation checks did not pass")
        if improvement <= minimum_improvement:
            reasons.append("candidate does not exceed the required improvement threshold")
        if reasons:
            return EvolutionDecision(False, improvement, tuple(reasons))
        return EvolutionDecision(True, improvement, ("candidate outperforms baseline",))
