"""Task status transition and resume authorization tests."""

from typing import Any

import pytest

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.scheduler import Scheduler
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


def test_task_recovers_after_scheduler_rejects_submission(tmp_path) -> None:
    state = StateStore(tmp_path / "state.json")
    scheduler = Scheduler(max_workers=1)
    scheduler.close()

    with Orchestrator(AgentRegistry(), state, scheduler=scheduler) as orchestrator:
        orchestrator.enqueue(
            Task("scheduler-recovery", "Recover after scheduler failure"),
            ExecutionPlan(
                "scheduler-recovery",
                (PlanStep("step-1", "Run after recovery"),),
            ),
        )
        executed: list[str] = []

        with pytest.raises(RuntimeError, match="scheduler is closed"):
            orchestrator.execute_task(
                "scheduler-recovery",
                lambda step: executed.append(step.id),
            )

        failed = orchestrator.get_task_record("scheduler-recovery")
        assert failed["task"]["status"] == "failed"
        assert failed["execution"]["failed_step"] is None
        assert failed["execution"]["error_type"] == "RuntimeError"
        assert failed["execution"]["attempts"] == 1
        assert failed["execution"]["completed_steps"] == []
        assert executed == []

    with Orchestrator(AgentRegistry(), state) as recovered:
        recovered.execute_task(
            "scheduler-recovery",
            lambda step: executed.append(step.id),
            resume=True,
        )

        completed = recovered.get_task_record("scheduler-recovery")
        assert completed["task"]["status"] == "completed"
        assert completed["execution"]["completed_steps"] == ["step-1"]
        assert completed["execution"]["attempts"] == 2
        assert executed == ["step-1"]
