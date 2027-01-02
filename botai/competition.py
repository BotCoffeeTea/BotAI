"""Deterministic candidate comparison and change-conflict detection."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Candidate:
    id: str
    quality_score: float
    tests_passed: bool
    security_findings: int = 0
    changed_paths: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("candidate id must be a non-empty string")
        if (
            isinstance(self.quality_score, bool)
            or not isinstance(self.quality_score, (int, float))
            or not math.isfinite(self.quality_score)
            or not 0 <= self.quality_score <= 100
        ):
            raise ValueError("quality_score must be a finite number between 0 and 100")
        if type(self.tests_passed) is not bool:
            raise ValueError("tests_passed must be a boolean")
        if (
            isinstance(self.security_findings, bool)
            or not isinstance(self.security_findings, int)
            or self.security_findings < 0
        ):
            raise ValueError("security_findings must be a non-negative integer")
        if not isinstance(self.changed_paths, tuple) or any(
            not isinstance(path, str) or not path.strip() for path in self.changed_paths
        ):
            raise ValueError("changed_paths must be a tuple of non-empty strings")
        if len(set(self.changed_paths)) != len(self.changed_paths):
            raise ValueError("changed_paths must be unique")

    @property
    def eligible(self) -> bool:
        return self.tests_passed and self.security_findings == 0

    @property
    def score(self) -> float:
        return self.quality_score if self.eligible else float("-inf")


class CompetitiveSolutionEngine:
    """Select the highest-scoring eligible candidate with stable tie-breaking."""

    @staticmethod
    def rank(candidates: tuple[Candidate, ...]) -> tuple[Candidate, ...]:
        if not isinstance(candidates, tuple) or not all(
            isinstance(item, Candidate) for item in candidates
        ):
            raise ValueError("candidates must be a tuple of Candidate instances")
        if len({item.id for item in candidates}) != len(candidates):
            raise ValueError("candidate IDs must be unique")
        return tuple(sorted(candidates, key=lambda item: (-item.score, item.id)))

    @classmethod
    def choose(cls, candidates: tuple[Candidate, ...]) -> Candidate:
        ranked = cls.rank(candidates)
        if not ranked or not ranked[0].eligible:
            raise ValueError("no candidate passed test and security gates")
        return ranked[0]

    @staticmethod
    def conflicts(candidates: tuple[Candidate, ...]) -> dict[str, tuple[str, ...]]:
        if not isinstance(candidates, tuple) or not all(
            isinstance(item, Candidate) for item in candidates
        ):
            raise ValueError("candidates must be a tuple of Candidate instances")
        owners: dict[str, list[str]] = {}
        for candidate in candidates:
            for path in candidate.changed_paths:
                owners.setdefault(path, []).append(candidate.id)
        return {
            path: tuple(sorted(ids))
            for path, ids in sorted(owners.items())
            if len(ids) > 1
        }
