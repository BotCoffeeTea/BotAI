"""Integration tests for role-scoped inference through the orchestrator."""

import pytest

from botai.orchestrator import Orchestrator
from botai.provider import GuardedProvider, ProviderAccessError, ProviderStatus
from botai.registry import AgentRegistry, AgentRole
from botai.state import StateStore


class FakeProvider:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    def status(self) -> ProviderStatus:
        return ProviderStatus("mock", True, 5)

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return "Agent response"


def make_registry(*, enabled: bool = True) -> AgentRegistry:
    registry = AgentRegistry()
    registry.register(
        AgentRole(
            "planner",
            "Planner",
            "architecture",
            ("planning",),
            enabled=enabled,
            responsibility="Create verifiable plans.",
        )
    )
    return registry


def test_orchestrator_runs_enabled_agent_through_guarded_provider(tmp_path) -> None:
    adapter = FakeProvider()
    provider = GuardedProvider(adapter, max_calls_per_run=1)
    orchestrator = Orchestrator(
        make_registry(),
        StateStore(tmp_path / "state.json"),
        provider=provider,
    )

    assert orchestrator.run_agent("planner", "Plan a safe change") == "Agent response"
    assert len(adapter.prompts) == 1
    assert "Role: Planner" in adapter.prompts[0]
    assert "Plan a safe change" in adapter.prompts[0]
    assert provider.calls_used == 1


def test_orchestrator_rejects_disabled_agent_without_spending_quota(tmp_path) -> None:
    adapter = FakeProvider()
    provider = GuardedProvider(adapter, max_calls_per_run=1)
    orchestrator = Orchestrator(
        make_registry(enabled=False),
        StateStore(tmp_path / "state.json"),
        provider=provider,
    )

    with pytest.raises(ValueError, match="disabled"):
        orchestrator.run_agent("planner", "Plan a safe change")

    assert adapter.prompts == []
    assert provider.calls_used == 0


def test_orchestrator_agent_runtime_fails_closed_without_provider(tmp_path) -> None:
    orchestrator = Orchestrator(
        make_registry(),
        StateStore(tmp_path / "state.json"),
    )

    with pytest.raises(ProviderAccessError, match="no verified free provider"):
        orchestrator.run_agent("planner", "Plan a safe change")
