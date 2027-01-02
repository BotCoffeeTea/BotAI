"""Runtime validation tests for competitive candidates."""

import pytest

from botai.competition import Candidate, CompetitiveSolutionEngine


@pytest.mark.parametrize("candidate_id", [None, 1, [], {}, ""])
def test_candidate_rejects_invalid_ids(candidate_id: object) -> None:
    with pytest.raises(ValueError, match="candidate id"):
        Candidate(candidate_id, 50, True)  # type: ignore[arg-type]


@pytest.mark.parametrize("score", [None, True, "50", float("nan"), float("inf"), -1, 101])
def test_candidate_rejects_invalid_quality_scores(score: object) -> None:
    with pytest.raises(ValueError, match="quality_score"):
        Candidate("candidate", score, True)  # type: ignore[arg-type]


@pytest.mark.parametrize("passed", [None, 0, 1, "yes"])
def test_candidate_requires_boolean_test_status(passed: object) -> None:
    with pytest.raises(ValueError, match="tests_passed"):
        Candidate("candidate", 50, passed)  # type: ignore[arg-type]


@pytest.mark.parametrize("count", [True, -1, 1.5, "0", None])
def test_candidate_rejects_invalid_security_finding_counts(count: object) -> None:
    with pytest.raises(ValueError, match="security_findings"):
        Candidate("candidate", 50, True, security_findings=count)  # type: ignore[arg-type]


@pytest.mark.parametrize("paths", [None, ["src/a.py"], ("",), (None,), (1,)])
def test_candidate_rejects_invalid_changed_paths(paths: object) -> None:
    with pytest.raises(ValueError, match="changed_paths"):
        Candidate("candidate", 50, True, changed_paths=paths)  # type: ignore[arg-type]


@pytest.mark.parametrize("candidates", [None, [], [Candidate("one", 50, True)], (None,)])
def test_competitive_engine_rejects_invalid_candidate_collections(
    candidates: object,
) -> None:
    with pytest.raises(ValueError, match="tuple of Candidate"):
        CompetitiveSolutionEngine.rank(candidates)  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="tuple of Candidate"):
        CompetitiveSolutionEngine.conflicts(candidates)  # type: ignore[arg-type]
