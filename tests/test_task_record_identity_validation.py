"""Regression tests for persisted task-record identity consistency."""

import pytest

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.state import StateStore


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("task_id", "task record IDs do not match"),
        ("plan_task_id", "task record IDs do not match"),
    ],
)
def test_get_task_record_rejects_mismatched_persisted_identity(
    tmp_path, field: str, message: str
) -> None:
    state = StateStore(tmp_path / "state.json")
    orchestrator = Orchestrator(AgentRegistry(), state)
    orchestrator.enqueue(
        Task("identity-check", "Check record identity"),
        ExecutionPlan("identity-check", (PlanStep("step-1", "Run step"),)),
    )

    def corrupt(data: dict) -> None:
        record = data["tasks"]["identity-check"]
        if field == "task_id":
            record["task"]["id"] = "different-task"
        else:
            record["plan"]["task_id"] = "different-task"

    state.update(corrupt)

    with pytest.raises(ValueError, match=message):
        orchestrator.get_task_record("identity-check")
