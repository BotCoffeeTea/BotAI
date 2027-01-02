"""Focused validation tests for persisted orchestrator task records."""

import pytest

from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.state import StateStore


def valid_record() -> dict:
    return {
        "task": {"id": "task-1", "status": "queued"},
        "plan": {
            "task_id": "task-1",
            "steps": [{"id": "step-1", "description": "Work", "depends_on": []}],
        },
        "execution": {"completed_steps": [], "failed_step": None, "attempts": 0},
    }


@pytest.mark.parametrize(
    ("section", "key", "value", "message"),
    [
        ("task", "id", "other", "IDs do not match"),
        ("plan", "task_id", "other", "IDs do not match"),
        ("task", "status", None, "task status must be a string"),
        ("plan", "steps", {}, "plan steps must be a list"),
        ("execution", "completed_steps", "step-1", "completed_steps must be a list"),
        ("execution", "completed_steps", [1], "completed_steps must be a list"),
        ("execution", "attempts", True, "attempts must be a non-negative integer"),
        ("execution", "attempts", -1, "attempts must be a non-negative integer"),
        ("execution", "failed_step", 7, "failed_step must be a string or null"),
    ],
    ids=[
        "task-id-mismatch",
        "plan-task-id-mismatch",
        "non-string-status",
        "non-list-steps",
        "non-list-completed-steps",
        "non-string-completed-step",
        "boolean-attempt-count",
        "negative-attempt-count",
        "invalid-failed-step",
    ],
)
def test_get_task_record_rejects_invalid_record_fields(
    tmp_path, section: str, key: str, value: object, message: str
) -> None:
    record = valid_record()
    record[section][key] = value
    store = StateStore(tmp_path / "state.json")
    store.save({"tasks": {"task-1": record}})
    orchestrator = Orchestrator(AgentRegistry(), store)

    with pytest.raises(ValueError, match=message):
        orchestrator.get_task_record("task-1")


@pytest.mark.parametrize(
    ("step", "message"),
    [
        (None, "plan step must be an object"),
        ({"id": 1, "description": "Work", "depends_on": []}, "step id and description"),
        ({"id": "step-1", "description": 1, "depends_on": []}, "step id and description"),
        (
            {"id": "step-1", "description": "Work", "depends_on": "step-0"},
            "dependencies must be a list",
        ),
        (
            {"id": "step-1", "description": "Work", "depends_on": [1]},
            "dependencies must be a list",
        ),
    ],
    ids=[
        "non-object-step",
        "non-string-step-id",
        "non-string-description",
        "non-list-dependencies",
        "non-string-dependency",
    ],
)
def test_get_task_record_rejects_invalid_plan_steps(
    tmp_path, step: object, message: str
) -> None:
    record = valid_record()
    record["plan"]["steps"] = [step]
    store = StateStore(tmp_path / "state.json")
    store.save({"tasks": {"task-1": record}})
    orchestrator = Orchestrator(AgentRegistry(), store)

    with pytest.raises(ValueError, match=message):
        orchestrator.get_task_record("task-1")
