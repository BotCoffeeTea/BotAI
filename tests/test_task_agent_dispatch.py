"""Tests for task-step scoped agent dispatch."""

import pytest

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.provider import GuardedProvider, ProviderStatus
from botai.registry import AgentRegistry, AgentRole
from botai.state import StateStore


class FakeProvider:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    def status(self) -> ProviderStatus:
        return ProviderStatus("mock", True, 5)

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return "Recommendation with verification criteria."


def build_orchestrator(tmp_path, *, enabled: bool = True) -> tuple[Orchestrator, FakeProvider]:
    registry = AgentRegistry()
    registry.register(
        AgentRole(
            "engineer",
            "Principal Engineer",
            "engineering",
            ("implementation", "review"),
            enabled=enabled,
            responsibility="Design safe, maintainable implementations.",
        )
    )
    adapter = FakeProvider()
    orchestrator = Orchestrator(
        registry,
        StateStore(tmp_path / "state.json"),
        provider=GuardedProvider(adapter, max_calls_per_run=2),
    )
    orchestrator.enqueue(
        Task(
            id="task-1",
            title="Improve module",
            description="Reduce complexity while preserving behavior.",
            agent_ids=("engineer",),
        ),
        ExecutionPlan(
            "task-1",
            (PlanStep("step-1", "Inspect module boundaries"),),
        ),
    )
    return orchestrator, adapter


def test_run_task_agent_dispatches_only_assigned_role_for_known_step(tmp_path) -> None:
    orchestrator, adapter = build_orchestrator(tmp_path)

    result = orchestrator.run_task_agent("task-1", "engineer", "step-1")

    assert result == "Recommendation with verification criteria."
    assert len(adapter.prompts) == 1
    assert "Task title: Improve module" in adapter.prompts[0]
    assert "Step description: Inspect module boundaries" in adapter.prompts[0]
    assert "Do not claim to have executed it" in adapter.prompts[0]


def test_run_task_agent_rejects_role_not_assigned_to_task(tmp_path) -> None:
    orchestrator, adapter = build_orchestrator(tmp_path)

    with pytest.raises(ValueError, match="not assigned"):
        orchestrator.run_task_agent("task-1", "unassigned", "step-1")

    assert adapter.prompts == []


def test_run_task_agent_rejects_unknown_step(tmp_path) -> None:
    orchestrator, adapter = build_orchestrator(tmp_path)

    with pytest.raises(KeyError, match="unknown step"):
        orchestrator.run_task_agent("task-1", "engineer", "missing")

    assert adapter.prompts == []


def test_run_task_agent_respects_disabled_role(tmp_path) -> None:
    orchestrator, adapter = build_orchestrator(tmp_path, enabled=False)

    with pytest.raises(ValueError, match="disabled"):
        orchestrator.run_task_agent("task-1", "engineer", "step-1")

    assert adapter.prompts == []
