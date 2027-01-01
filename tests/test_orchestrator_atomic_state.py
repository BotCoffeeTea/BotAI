"""Concurrency tests for atomic orchestrator state mutations."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.state import StateStore


def test_concurrent_enqueue_preserves_all_distinct_tasks(tmp_path) -> None:
    state_path = tmp_path / "state.json"
    orchestrators = [
        Orchestrator(AgentRegistry(), StateStore(state_path)) for _ in range(8)
    ]

    def enqueue(index: int) -> None:
        task_id = f"task-{index}"
        orchestrators[index].enqueue(
            Task(task_id, f"Task {index}"),
            ExecutionPlan(task_id, (PlanStep("step", "Work"),)),
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(enqueue, range(8)))

    records = StateStore(state_path).load()["tasks"]
    assert set(records) == {f"task-{index}" for index in range(8)}


def test_concurrent_enqueue_of_duplicate_task_has_one_winner(tmp_path) -> None:
    state_path = tmp_path / "state.json"
    orchestrators = [
        Orchestrator(AgentRegistry(), StateStore(state_path)) for _ in range(2)
    ]

    def enqueue(orchestrator: Orchestrator) -> str:
        orchestrator.enqueue(
            Task("duplicate", "Same task"),
            ExecutionPlan("duplicate", (PlanStep("step", "Work"),)),
        )
        return "created"

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(enqueue, item) for item in orchestrators]

    outcomes = []
    for future in futures:
        try:
            outcomes.append(future.result())
        except ValueError as exc:
            outcomes.append(str(exc))

    assert outcomes.count("created") == 1
    assert sum("task already exists: duplicate" in item for item in outcomes) == 1
    assert set(StateStore(state_path).load()["tasks"]) == {"duplicate"}
