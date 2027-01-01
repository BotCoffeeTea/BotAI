"""Task record lookup input validation tests."""

import pytest

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.state import StateStore


@pytest.fixture
def orchestrator(tmp_path) -> Orchestrator:
    instance = Orchestrator(AgentRegistry(), StateStore(tmp_path / "state.json"))
    instance.enqueue(
        Task("task-1", "Inspect task"),
        ExecutionPlan("task-1", (PlanStep("step-1", "Run step"),)),
    )
    return instance


@pytest.mark.parametrize("task_id", [None, 1, [], {}, "", "   "])
def test_get_task_record_rejects_invalid_identifiers_before_loading_state(
    tmp_path, task_id: object
) -> None:
    orchestrator = Orchestrator(AgentRegistry(), StateStore(tmp_path / "missing.json"))

    with pytest.raises(ValueError, match="task_id must be a non-empty string"):
        orchestrator.get_task_record(task_id)  # type: ignore[arg-type]


def test_get_task_record_returns_existing_valid_record(orchestrator: Orchestrator) -> None:
    record = orchestrator.get_task_record("task-1")

    assert record["task"]["id"] == "task-1"
    assert record["plan"]["task_id"] == "task-1"


def test_get_task_record_reports_unknown_identifier(orchestrator: Orchestrator) -> None:
    with pytest.raises(KeyError, match="unknown task"):
        orchestrator.get_task_record("missing")
