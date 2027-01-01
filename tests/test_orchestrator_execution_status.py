"""Task status transition and resume authorization tests."""

from typing import Any

import pytest

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.state import StateStore


@pytest.mark.parametrize(
    ("initial_status", "resume", "should_execute"),
    [
        ("completed", True, False),
        ("running", False, False),
        ("running", True, True),
    ],
    ids=["completed-never-replays", "running-requires-resume", "running-resumes"],
)
def test_execution_respects_task_status_and_resume_flag(
    tmp_path, initial_status: str, resume: bool, should_execute: bool
) -> None:
    state = StateStore(tmp_path / "state.json")
    with Orchestrator(AgentRegistry(), state) as orchestrator:
        orchestrator.enqueue(
            Task("status-guard", "Check execution status"),
            ExecutionPlan("status-guard", (PlanStep("step-1", "Work"),)),
        )

        def set_status(data: dict[str, Any]) -> None:
            data["tasks"]["status-guard"]["task"]["status"] = initial_status

        state.update(set_status)
        executed: list[str] = []

        if should_execute:
            orchestrator.execute_task(
                "status-guard",
                lambda step: executed.append(step.id),
                resume=resume,
            )
            record = orchestrator.get_task_record("status-guard")
            assert record["task"]["status"] == "completed"
            assert record["execution"]["completed_steps"] == ["step-1"]
            assert executed == ["step-1"]
        else:
            with pytest.raises(
                ValueError,
                match=f"task cannot run from status: {initial_status}",
            ):
                orchestrator.execute_task(
                    "status-guard",
                    lambda step: executed.append(step.id),
                    resume=resume,
                )
            record = orchestrator.get_task_record("status-guard")
            assert record["task"]["status"] == initial_status
            assert executed == []
