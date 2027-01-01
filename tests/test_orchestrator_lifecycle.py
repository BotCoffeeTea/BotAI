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
