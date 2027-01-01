"""Public Orchestrator method input validation tests."""

import pytest

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.state import StateStore


@pytest.fixture
def orchestrator(tmp_path) -> Orchestrator:
    instance = Orchestrator(AgentRegistry(), StateStore(tmp_path / "state.json"))
    instance.enqueue(
        Task("task-1", "Validate inputs"),
        ExecutionPlan("task-1", (PlanStep("step-1", "Run step"),)),
    )
    return instance


@pytest.mark.parametrize(
    ("task", "plan", "message"),
    [
        (None, ExecutionPlan("task-1", (PlanStep("step-1", "Step"),)), "task must be"),
        (Task("task-1", "Task"), None, "plan must be"),
        ("task", ExecutionPlan("task-1", (PlanStep("step-1", "Step"),)), "task must be"),
    ],
)
def test_enqueue_rejects_invalid_model_arguments(
    orchestrator: Orchestrator, task: object, plan: object, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        orchestrator.enqueue(task, plan)


@pytest.mark.parametrize("task_id", ["", "   ", None, 7])
def test_execute_task_rejects_invalid_task_id_before_loading_state(
    tmp_path, task_id: object
) -> None:
    orchestrator = Orchestrator(AgentRegistry(), StateStore(tmp_path / "missing.json"))

    with pytest.raises(ValueError, match="task_id must be a non-empty string"):
        orchestrator.execute_task(task_id, lambda step: None)


@pytest.mark.parametrize("callback", [None, "not-callable", 3])
def test_execute_task_rejects_non_callable_handler(
    orchestrator: Orchestrator, callback: object
) -> None:
    with pytest.raises(ValueError, match="execute_step must be callable"):
        orchestrator.execute_task("task-1", callback)


@pytest.mark.parametrize("resume", [None, 0, 1, "yes"])
def test_execute_task_requires_boolean_resume(
    orchestrator: Orchestrator, resume: object
) -> None:
    with pytest.raises(ValueError, match="resume must be a boolean"):
        orchestrator.execute_task("task-1", lambda step: None, resume=resume)
