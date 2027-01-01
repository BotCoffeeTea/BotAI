"""Validation tests for durable task execution checkpoints."""

from typing import Any

import pytest

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.state import StateStore


@pytest.mark.parametrize(
    "completed_steps",
    [
        ["step-1", "step-1"],
        ["unknown-step"],
        ["step-2"],
    ],
    ids=["duplicate-step", "unknown-step", "dependency-gap"],
)
def test_resume_rejects_invalid_durable_checkpoints(
    tmp_path, completed_steps: list[str]
) -> None:
    state = StateStore(tmp_path / "state.json")
    with Orchestrator(AgentRegistry(), state) as orchestrator:
        orchestrator.enqueue(
            Task("invalid-checkpoint", "Reject invalid recovery state"),
            ExecutionPlan(
                "invalid-checkpoint",
                (
                    PlanStep("step-1", "First step"),
                    PlanStep("step-2", "Second step", ("step-1",)),
                ),
            ),
        )

        def interrupt(_step: PlanStep) -> None:
            raise RuntimeError("simulated interruption")

        with pytest.raises(RuntimeError, match="simulated interruption"):
            orchestrator.execute_task("invalid-checkpoint", interrupt)

        def corrupt_checkpoint(data: dict[str, Any]) -> None:
            tasks = data["tasks"]
            record = tasks["invalid-checkpoint"]
            record["execution"]["completed_steps"] = completed_steps

        state.update(corrupt_checkpoint)

        executed: list[str] = []
        with pytest.raises(ValueError, match="execution checkpoint"):
            orchestrator.execute_task(
                "invalid-checkpoint",
                lambda step: executed.append(step.id),
                resume=True,
            )

        record = orchestrator.get_task_record("invalid-checkpoint")
        assert record["task"]["status"] == "failed"
        assert record["execution"]["completed_steps"] == completed_steps
        assert executed == []
