"""Tests for task-step scoped agent dispatch."""

import json
from pathlib import Path

import pytest

from botai.models import ExecutionPlan, PlanStep, Task, TaskAgentResult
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


def test_run_task_agent_result_includes_validated_context_and_timestamp(tmp_path) -> None:
    orchestrator, adapter = build_orchestrator(tmp_path)

    result = orchestrator.run_task_agent_result("task-1", "engineer", "step-1")

    assert isinstance(result, TaskAgentResult)
    assert result.task_id == "task-1"
    assert result.role_id == "engineer"
    assert result.step_id == "step-1"
    assert result.response == "Recommendation with verification criteria."
    assert result.generated_at.endswith("+00:00") or result.generated_at.endswith("Z")
    assert len(adapter.prompts) == 1


def test_run_task_agent_preserves_string_return_type(tmp_path) -> None:
    orchestrator, _ = build_orchestrator(tmp_path)

    result = orchestrator.run_task_agent("task-1", "engineer", "step-1")

    assert isinstance(result, str)


def test_task_agent_result_rejects_invalid_fields() -> None:
    with pytest.raises(ValueError, match="response"):
        TaskAgentResult("task-1", "engineer", "step-1", "  ")
    with pytest.raises(ValueError, match="timezone-aware"):
        TaskAgentResult("task-1", "engineer", "step-1", "Valid response", "2027-01-01T00:00:00")


def test_task_agent_result_round_trips_through_dict() -> None:
    original = TaskAgentResult(
        "task-1", "engineer", "step-1", "Review this proposal.", "2027-01-01T00:00:00+00:00"
    )

    assert TaskAgentResult.from_dict(original.to_dict()) == original


def test_task_agent_result_rejects_missing_and_unknown_fields() -> None:
    payload = TaskAgentResult("task-1", "engineer", "step-1", "Review.").to_dict()
    del payload["response"]
    with pytest.raises(ValueError, match="fields"):
        TaskAgentResult.from_dict(payload)
    payload["unexpected"] = "value"
    with pytest.raises(ValueError, match="fields"):
        TaskAgentResult.from_dict(payload)


def test_task_agent_result_rejects_non_string_values() -> None:
    payload = TaskAgentResult("task-1", "engineer", "step-1", "Review.").to_dict()
    payload["response"] = 7
    with pytest.raises(ValueError, match="response"):
        TaskAgentResult.from_dict(payload)


def test_task_agent_result_schema_matches_model_contract() -> None:
    schema_path = Path(__file__).parents[1] / "schemas" / "task-agent-result.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {
        "task_id", "role_id", "step_id", "response", "generated_at"
    }
    assert set(schema["properties"]) == set(schema["required"])
    assert schema["properties"]["generated_at"]["format"] == "date-time"
