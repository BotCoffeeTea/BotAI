"""Regression tests for persisted task prompt-field validation."""

from typing import Any

import pytest

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.state import StateStore


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("title", None, "task title must be a non-empty string"),
        ("title", "  ", "task title must be a non-empty string"),
        ("description", None, "task description must be a string"),
    ],
)
def test_task_record_rejects_invalid_prompt_fields_before_agent_use(
    tmp_path, field: str, value: object, message: str
) -> None:
    state = StateStore(tmp_path / "state.json")
    orchestrator = Orchestrator(AgentRegistry(), state)
    orchestrator.enqueue(
        Task("prompt-validation", "Validate persisted prompt fields", "Task details"),
        ExecutionPlan("prompt-validation", (PlanStep("step-1", "Run step"),)),
    )

    def corrupt(data: dict[str, Any]) -> None:
        data["tasks"]["prompt-validation"]["task"][field] = value

    state.update(corrupt)

    with pytest.raises(ValueError, match=message):
        orchestrator.get_task_record("prompt-validation")
