"""Regression tests for malformed persisted task-record field types."""

from typing import Any

import pytest

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.state import StateStore


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("status", None, "task status must be a string"),
        ("step_id", 7, "plan step id and description must be strings"),
        ("step_description", None, "plan step id and description must be strings"),
        ("dependencies", "step-0", "plan step dependencies must be a list of strings"),
        ("completed_steps", [1], "execution completed_steps must be a list of strings"),
        ("failed_step", 1, "execution failed_step must be a string or null"),
    ],
)
def test_get_task_record_rejects_malformed_persisted_field_types(
    tmp_path, field: str, value: object, message: str
) -> None:
    state = StateStore(tmp_path / "state.json")
    orchestrator = Orchestrator(AgentRegistry(), state)
    orchestrator.enqueue(
        Task("field-validation", "Validate persisted fields"),
        ExecutionPlan("field-validation", (PlanStep("step-1", "Run step"),)),
    )

    def corrupt(data: dict[str, Any]) -> None:
        record = data["tasks"]["field-validation"]
        if field == "status":
            record["task"]["status"] = value
        elif field == "step_id":
            record["plan"]["steps"][0]["id"] = value
        elif field == "step_description":
            record["plan"]["steps"][0]["description"] = value
        elif field == "dependencies":
            record["plan"]["steps"][0]["depends_on"] = value
        elif field == "completed_steps":
            record["execution"]["completed_steps"] = value
        else:
            record["execution"]["failed_step"] = value

    state.update(corrupt)

    with pytest.raises(ValueError, match=message):
        orchestrator.get_task_record("field-validation")
