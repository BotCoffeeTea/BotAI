"""Explicit orchestrator integration tests for task-agent result persistence."""

import pytest

from botai.models import ExecutionPlan, PlanStep, Task, TaskAgentResult
from botai.orchestrator import Orchestrator
from botai.provider import GuardedProvider, ProviderStatus
from botai.registry import AgentRegistry, AgentRole
from botai.result_store import TaskAgentResultStore
from botai.state import StateStore


class FakeProvider:
    def status(self) -> ProviderStatus:
        return ProviderStatus("mock", True, 5)

    def generate(self, prompt: str) -> str:
        return "Recommendation with verification criteria."


def build_orchestrator(tmp_path, *, with_store: bool) -> Orchestrator:
    registry = AgentRegistry()
    registry.register(
        AgentRole(
            "engineer",
            "Principal Engineer",
            "engineering",
            ("implementation",),
            enabled=True,
            responsibility="Design safe implementations.",
        )
    )
    store = TaskAgentResultStore(tmp_path / "results.jsonl") if with_store else None
    orchestrator = Orchestrator(
        registry,
        StateStore(tmp_path / "state.json"),
        provider=GuardedProvider(FakeProvider(), max_calls_per_run=2),
        result_store=store,
    )
    orchestrator.enqueue(
        Task("task-1", "Improve module", agent_ids=("engineer",)),
        ExecutionPlan("task-1", (PlanStep("step-1", "Inspect module"),)),
    )
    return orchestrator


def test_inference_does_not_persist_implicitly_even_with_store(tmp_path) -> None:
    orchestrator = build_orchestrator(tmp_path, with_store=True)

    result = orchestrator.run_task_agent_result("task-1", "engineer", "step-1")

    assert isinstance(result, TaskAgentResult)
    assert not (tmp_path / "results.jsonl").exists()


def test_explicit_persist_and_list_through_orchestrator(tmp_path) -> None:
    orchestrator = build_orchestrator(tmp_path, with_store=True)
    result = TaskAgentResult("task-1", "engineer", "step-1", "Reviewed.")

    saved = orchestrator.persist_task_agent_result(result, idempotency_key="request-1")

    assert saved["result"] == result.to_dict()
    assert orchestrator.list_task_agent_results(task_id="task-1") == (saved,)
    assert orchestrator.list_task_agent_results(role_id="auditor") == ()


def test_result_store_is_required_for_persistence_methods(tmp_path) -> None:
    orchestrator = build_orchestrator(tmp_path, with_store=False)
    result = TaskAgentResult("task-1", "engineer", "step-1", "Reviewed.")

    with pytest.raises(RuntimeError, match="no task-agent result store"):
        orchestrator.persist_task_agent_result(result)
    with pytest.raises(RuntimeError, match="no task-agent result store"):
        orchestrator.list_task_agent_results()


def test_persist_rejects_unvalidated_result(tmp_path) -> None:
    orchestrator = build_orchestrator(tmp_path, with_store=True)

    with pytest.raises(ValueError, match="TaskAgentResult"):
        orchestrator.persist_task_agent_result({"response": "not validated"})  # type: ignore[arg-type]
