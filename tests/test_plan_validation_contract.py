"""Regression tests for the public plan validation contract."""

import pytest

from botai.models import PlanStep, validate_plan


@pytest.mark.parametrize("steps", [None, [], ["step"], (None,), (object(),)])
def test_validate_plan_rejects_non_tuple_or_non_step_values(steps) -> None:
    with pytest.raises(ValueError, match="tuple of PlanStep"):
        validate_plan(steps)


def test_validate_plan_accepts_empty_tuple() -> None:
    validate_plan(())


def test_validate_plan_accepts_valid_dependency_graph() -> None:
    validate_plan(
        (
            PlanStep("first", "First"),
            PlanStep("second", "Second", ("first",)),
            PlanStep("third", "Third", ("first",)),
            PlanStep("fourth", "Fourth", ("second", "third")),
        )
    )


def test_validate_plan_rejects_duplicate_step_ids() -> None:
    with pytest.raises(ValueError, match="IDs must be unique"):
        validate_plan((PlanStep("same", "First"), PlanStep("same", "Second")))


def test_validate_plan_rejects_missing_dependency() -> None:
    with pytest.raises(ValueError, match="unknown dependencies"):
        validate_plan((PlanStep("step", "Step", ("missing",)),))


def test_validate_plan_rejects_dependency_cycle() -> None:
    with pytest.raises(ValueError, match="dependency cycle"):
        validate_plan(
            (
                PlanStep("first", "First", ("second",)),
                PlanStep("second", "Second", ("first",)),
            )
        )
