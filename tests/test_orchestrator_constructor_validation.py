"""Orchestrator constructor dependency contract tests."""

import pytest

from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.scheduler import Scheduler
from botai.state import StateStore


def test_orchestrator_rejects_invalid_registry(tmp_path) -> None:
    with pytest.raises(ValueError, match="registry"):
        Orchestrator(object(), StateStore(tmp_path / "state.json"))  # type: ignore[arg-type]


def test_orchestrator_rejects_invalid_state_store() -> None:
    with pytest.raises(ValueError, match="state"):
        Orchestrator(AgentRegistry(), object())  # type: ignore[arg-type]


def test_orchestrator_rejects_invalid_provider(tmp_path) -> None:
    with pytest.raises(ValueError, match="provider"):
        Orchestrator(
            AgentRegistry(),
            StateStore(tmp_path / "state.json"),
            provider=object(),  # type: ignore[arg-type]
        )


def test_orchestrator_rejects_invalid_scheduler(tmp_path) -> None:
    with pytest.raises(ValueError, match="scheduler"):
        Orchestrator(
            AgentRegistry(),
            StateStore(tmp_path / "state.json"),
            scheduler=object(),  # type: ignore[arg-type]
        )


def test_orchestrator_accepts_valid_dependencies(tmp_path) -> None:
    scheduler = Scheduler(max_workers=1)
    orchestrator = Orchestrator(
        AgentRegistry(), StateStore(tmp_path / "state.json"), scheduler=scheduler
    )
    orchestrator.close()
    assert scheduler.submit(lambda: "available").result(timeout=2) == "available"
    scheduler.close()
