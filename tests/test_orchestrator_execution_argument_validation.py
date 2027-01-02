"""Regression tests for orchestrator execution argument validation."""

import pytest

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.state import StateStore


@pytest.mark.parametrize("task_id", [None, 1, [], {}, "", "   "])
def test_execute_task_rejects_invalid_task_id_before_execution(
    tmp_path, task_id: object
) -> None:
    state = StateStore(tmp_path / "state.json")
    orchestrator = Orchestrator(AgentRegistry(), state)

    with pytest.raises(ValueError, match="task_id must be a non-empty string"):
        orchestrator.execute_task(task_id, lambda step: None)  # type: ignore[arg-type]

    assert state.load() == {}


def test_execute_task_rejects_non_callable_handler(tmp_path) -> None:
    orchestrator = Orchestrator(
        AgentRegistry(), StateStore(tmp_path / "state.json")
    )

    with pytest.raises(ValueError, match="execute_step must be callable"):
        orchestrator.execute_task("task-1", None)  # type: ignore[arg-type]


@pytest.mark.parametrize("resume", [None, 0, 1, "true", [], {}])
def test_execute_task_rejects_non_boolean_resume_flag(
    tmp_path, resume: object
) -> None:
    state = StateStore(tmp_path / "state.json")
    orchestrator = Orchestrator(AgentRegistry(), state)
    orchestrator.enqueue(
        Task("task-1", "Validate execution arguments"),
        ExecutionPlan("task-1", (PlanStep("step-1", "Run step"),)),
    )

    with pytest.raises(ValueError, match="resume must be a boolean"):
        orchestrator.execute_task(
            "task-1", lambda step: None, resume=resume  # type: ignore[arg-type]
        )

    assert orchestrator.get_task_record("task-1")["execution"]["attempts"] == 0
