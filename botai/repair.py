"""Bounded repair orchestration with explicit stop conditions."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RepairResult:
    passed: bool
    attempts: int
    history: tuple[bool, ...]
    stop_reason: str


class BoundedRepairLoop:
    """Run a caller-provided repair step without unbounded retries or hidden side effects."""

    def __init__(self, max_attempts: int = 2) -> None:
        if max_attempts < 0:
            raise ValueError("max_attempts cannot be negative")
        self.max_attempts = max_attempts

    def run(
        self,
        check: Callable[[], bool],
        repair: Callable[[int], bool],
    ) -> RepairResult:
        if check():
            return RepairResult(True, 0, (), "quality_gate_passed")
        history: list[bool] = []
        for attempt in range(1, self.max_attempts + 1):
            improved = repair(attempt)
            history.append(improved)
            if not improved:
                return RepairResult(False, attempt, tuple(history), "no_improvement")
            if check():
                return RepairResult(True, attempt, tuple(history), "quality_gate_passed")
        return RepairResult(False, len(history), tuple(history), "attempt_limit_reached")
