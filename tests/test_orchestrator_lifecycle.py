"""Orchestrator-owned scheduler lifecycle regression tests."""

import pytest

from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.scheduler import Scheduler
from botai.state import StateStore


def test_orchestrator_close_shuts_down_its_owned_scheduler(tmp_path) -> None:
    orchestrator = Orchestrator(AgentRegistry(), StateStore(tmp_path / "state.json"))

    assert orchestrator.scheduler.submit(lambda: "ready").result(timeout=2) == "ready"
    orchestrator.close()
    orchestrator.close()

    with pytest.raises(RuntimeError, match="closed"):
        orchestrator.scheduler.submit(lambda: None)


def test_orchestrator_context_manager_closes_owned_scheduler(tmp_path) -> None:
    with Orchestrator(AgentRegistry(), StateStore(tmp_path / "state.json")) as orchestrator:
        assert orchestrator.scheduler.submit(lambda: "ready").result(timeout=2) == "ready"

    with pytest.raises(RuntimeError, match="closed"):
        orchestrator.scheduler.submit(lambda: None)


def test_orchestrator_does_not_close_injected_scheduler(tmp_path) -> None:
    scheduler = Scheduler(max_workers=1)
    orchestrator = Orchestrator(
        AgentRegistry(),
        StateStore(tmp_path / "state.json"),
        scheduler=scheduler,
    )

    orchestrator.close()
    assert scheduler.submit(lambda: "still available").result(timeout=2) == "still available"
    scheduler.close()


@pytest.mark.parametrize(
    ("registry", "state", "message"),
    [
        (None, StateStore, "registry must be an AgentRegistry instance"),
        (AgentRegistry, None, "state must be a StateStore instance"),
    ],
)
def test_orchestrator_rejects_invalid_required_dependencies(
    tmp_path, registry, state, message: str
) -> None:
    actual_registry = registry() if registry is AgentRegistry else registry
    actual_state = state(tmp_path / "state.json") if state is StateStore else state

    with pytest.raises(ValueError, match=message):
        Orchestrator(actual_registry, actual_state)


@pytest.mark.parametrize(
    ("keyword", "message"),
    [
        ("provider", "provider must be a GuardedProvider instance or None"),
        ("scheduler", "scheduler must be a Scheduler instance or None"),
        ("result_store", "result_store must be a TaskAgentResultStore instance or None"),
    ],
)
def test_orchestrator_rejects_invalid_optional_dependencies(
    tmp_path, keyword: str, message: str
) -> None:
    kwargs = {keyword: object()}

    with pytest.raises(ValueError, match=message):
        Orchestrator(AgentRegistry(), StateStore(tmp_path / "state.json"), **kwargs)
