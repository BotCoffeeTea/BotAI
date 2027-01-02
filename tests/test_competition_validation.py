"""Validation tests for competitive candidate inputs."""

import pytest

from botai.competition import Candidate, CompetitiveSolutionEngine


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"id": " "}, "candidate id must be non-empty"),
        ({"quality_score": -0.1}, "quality_score must be between 0 and 100"),
        ({"quality_score": 100.1}, "quality_score must be between 0 and 100"),
        ({"security_findings": -1}, "security_findings cannot be negative"),
        (
            {"changed_paths": ("src/module.py", "src/module.py")},
            "changed_paths must be unique",
        ),
    ],
)
def test_candidate_rejects_invalid_fields(kwargs, message):
    values = {
        "id": "candidate",
        "quality_score": 50,
        "tests_passed": True,
    }
    values.update(kwargs)

    with pytest.raises(ValueError, match=message):
        Candidate(**values)


def test_competitive_engine_rejects_duplicate_candidate_ids():
    candidates = (
        Candidate("same", 90, True),
        Candidate("same", 80, True),
    )

    with pytest.raises(ValueError, match="candidate IDs must be unique"):
        CompetitiveSolutionEngine.rank(candidates)
