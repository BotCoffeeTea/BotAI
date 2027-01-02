"""Regression tests for malformed persisted orchestrator status and plans."""

from typing import Any

import pytest

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.state import StateStore


def _stored_orchestrator(tmp_path) -> tuple[Orchestrator, StateStore]:
    state = StateStore(tmp_path / "state.json")
    orchestrator = Orchestrator(AgentRegistry(), state)
    orchestrator.enqueue(
        Task("stored-validation", "Validate persisted execution"),
        ExecutionPlan("stored-validation", (PlanStep("step-1", "Run step"),)),
    )
    return orchestrator, state


def test_resume_rejects_unknown_persisted_task_status(tmp_path) -> None:
    orchestrator, state = _stored_orchestrator(tmp_path)

    def corrupt(data: dict[str, Any]) -> None:
        data["tasks"]["stored-validation"]["task"]["status"] = "not-a-task-status"

    state.update(corrupt)

    with pytest.raises(ValueError, match="task record contains an unknown status"):
        orchestrator.execute_task("stored-validation", lambda step: None, resume=True)


def test_resume_rejects_invalid_persisted_execution_plan(tmp_path) -> None:
    orchestrator, state = _stored_orchestrator(tmp_path)

    def corrupt(data: dict[str, Any]) -> None:
        data["tasks"]["stored-validation"]["task"]["status"] = "failed"
        data["tasks"]["stored-validation"]["plan"]["steps"][0]["depends_on"] = [
            "missing-step"
        ]

    state.update(corrupt)

    with pytest.raises(ValueError, match="stored execution plan is invalid"):
        orchestrator.execute_task("stored-validation", lambda step: None, resume=True)
