"""Tests for task-agent dispatch input and persisted assignment validation."""

import pytest

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.provider import GuardedProvider, ProviderStatus
from botai.registry import AgentRegistry, AgentRole
from botai.state import StateStore


class FakeProvider:
    def status(self) -> ProviderStatus:
        return ProviderStatus("mock", True, 5)

    def generate(self, prompt: str) -> str:
        return "Recommendation with verification criteria."


def build_orchestrator(tmp_path):
    registry = AgentRegistry()
    registry.register(
        AgentRole("engineer", "Engineer", "engineering", ("review",), enabled=True)
    )
    store = StateStore(tmp_path / "state.json")
    orchestrator = Orchestrator(
        registry,
        store,
        provider=GuardedProvider(FakeProvider(), max_calls_per_run=2),
    )
    orchestrator.enqueue(
        Task("task-1", "Improve module", "Review module.", agent_ids=("engineer",)),
        ExecutionPlan("task-1", (PlanStep("step-1", "Inspect module"),)),
    )
    return orchestrator, store


@pytest.mark.parametrize(
    ("task_id", "role_id", "step_id", "message"),
    [
        ("", "engineer", "step-1", "task_id"),
        ("task-1", " ", "step-1", "role_id"),
        ("task-1", "engineer", "", "step_id"),
    ],
)
def test_task_agent_dispatch_rejects_empty_identifiers(
    tmp_path, task_id, role_id, step_id, message
):
    orchestrator, _ = build_orchestrator(tmp_path)

    with pytest.raises(ValueError, match=message):
        orchestrator.run_task_agent_result(task_id, role_id, step_id)


@pytest.mark.parametrize("agent_ids", [None, "engineer", [1], {}])
def test_task_agent_dispatch_rejects_malformed_stored_agent_assignments(
    tmp_path, agent_ids
):
    orchestrator, store = build_orchestrator(tmp_path)
    data = store.load()
    data["tasks"]["task-1"]["task"]["agent_ids"] = agent_ids
    store.save(data)

    with pytest.raises(ValueError, match="stored task agent_ids"):
        orchestrator.run_task_agent_result("task-1", "engineer", "step-1")
