"""Evidence-based, human-controlled continuous evolution decisions."""

from __future__ import annotations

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
        if not self.name.strip():
            raise ValueError("metric name must be non-empty")


@dataclass(frozen=True, slots=True)
class EvolutionDecision:
    recommended: bool
    improvement: float
    reasons: tuple[str, ...]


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
        if baseline.name != candidate.name:
            raise ValueError("baseline and candidate metric names must match")
        if baseline.direction != candidate.direction:
            raise ValueError("baseline and candidate metric directions must match")
        if minimum_improvement < 0:
            raise ValueError("minimum_improvement must be non-negative")

        delta = candidate.value - baseline.value
        improvement = delta if baseline.direction is Direction.HIGHER else -delta
        reasons: list[str] = []
        if not checks_passed:
            reasons.append("candidate validation checks did not pass")
        if improvement <= minimum_improvement:
            reasons.append("candidate does not exceed the required improvement threshold")
        if reasons:
            return EvolutionDecision(False, improvement, tuple(reasons))
        return EvolutionDecision(True, improvement, ("candidate outperforms baseline",))
