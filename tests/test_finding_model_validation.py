"""Strict runtime validation tests for quality finding models."""

import pytest

from botai.quality import Finding, Severity


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", None),
        ("id", 1),
        ("id", ""),
        ("id", " "),
        ("id", "\\t\\n"),
        ("title", None),
        ("title", 1),
        ("title", ""),
        ("title", "\\t\\n"),
        ("source", None),
        ("source", 1),
        ("source", ""),
        ("source", "\\t\\n"),
    ],
)
def test_finding_rejects_invalid_required_string_fields(field: str, value: object) -> None:
    values = {"id": "finding-1", "title": "Issue", "severity": Severity.LOW, "source": "test"}
    values[field] = value
    with pytest.raises(ValueError, match=f"finding {field}"):
        Finding(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize("severity", [None, "high", 1, []])
def test_finding_rejects_non_severity_values(severity: object) -> None:
    with pytest.raises(ValueError, match="severity"):
        Finding("finding-1", "Issue", severity)  # type: ignore[arg-type]


@pytest.mark.parametrize("path", ["", " ", "\\t", 1, [], {}])
def test_finding_rejects_invalid_optional_paths(path: object) -> None:
    with pytest.raises(ValueError, match="path"):
        Finding("finding-1", "Issue", Severity.LOW, path=path)  # type: ignore[arg-type]


def test_finding_accepts_valid_fields_and_optional_missing_path() -> None:
    finding = Finding("finding-1", "Issue", Severity.HIGH, "red-team", "src/app.py")
    assert finding.path == "src/app.py"
    assert Finding("finding-2", "Another issue", Severity.LOW).path is None
