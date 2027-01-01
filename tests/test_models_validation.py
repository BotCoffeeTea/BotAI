"""Strict input validation tests for task and execution models."""

from datetime import UTC, datetime

import pytest

from botai.models import ExecutionPlan, PlanStep, Task, TaskStatus

VALID_TIME = "2027-01-01T00:00:00+00:00"


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"id": None}, "task id"),
        ({"id": " "}, "task id"),
        ({"title": None}, "task title"),
        ({"description": 3}, "task description"),
        ({"status": "queued"}, "task status"),
        ({"agent_ids": ["planner"]}, "agent_ids"),
        ({"agent_ids": ("planner", "")}, "agent_ids"),
        ({"agent_ids": ("planner", "planner")}, "agent_ids must be unique"),
        ({"created_at": "2027-01-01T00:00:00"}, "timezone-aware"),
        ({"created_at": "not-a-date"}, "timezone-aware"),
    ],
)
def test_task_rejects_invalid_fields(kwargs, message) -> None:
    values = {
        "id": "task-1",
        "title": "Task",
        "status": TaskStatus.QUEUED,
        "agent_ids": (),
        "created_at": VALID_TIME,
    }
    values.update(kwargs)
    with pytest.raises(ValueError, match=message):
        Task(**values)


def test_task_accepts_valid_timezone_aware_timestamp() -> None:
    task = Task("task-1", "Task", created_at=VALID_TIME)
    assert task.created_at == VALID_TIME


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"id": None}, "step id"),
        ({"description": ""}, "step description"),
        ({"depends_on": ["first"]}, "tuple of non-empty strings"),
        ({"depends_on": ("first", "")}, "tuple of non-empty strings"),
        ({"depends_on": ("first", "first")}, "dependencies must be unique"),
    ],
)
def test_plan_step_rejects_invalid_fields(kwargs, message) -> None:
    values = {"id": "step", "description": "Step", "depends_on": ()}
    values.update(kwargs)
    with pytest.raises(ValueError, match=message):
        PlanStep(**values)


@pytest.mark.parametrize(
    ("task_id", "steps", "message"),
    [
        (None, (), "task_id"),
        ("task", [], "tuple of PlanStep"),
        ("task", ("not-a-step",), "tuple of PlanStep"),
    ],
)
def test_execution_plan_rejects_invalid_fields(task_id, steps, message) -> None:
    with pytest.raises(ValueError, match=message):
        ExecutionPlan(task_id, steps)


def test_execution_plan_accepts_valid_steps() -> None:
    plan = ExecutionPlan("task", (PlanStep("step", "Step"),))
    assert plan.task_id == "task"
    assert len(plan.steps) == 1
