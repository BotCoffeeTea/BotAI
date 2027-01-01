"""Cross-process tests for single-owner task execution."""

import multiprocessing
from pathlib import Path

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.state import StateStore


def _execute_shared_task(
    state_path: str,
    marker_path: str,
    barrier: object,
    outcomes: object,
) -> None:
    orchestrator = Orchestrator(AgentRegistry(), StateStore(state_path))
    barrier.wait(timeout=15)

    def record_execution(_: PlanStep) -> None:
        with Path(marker_path).open("a", encoding="utf-8") as stream:
            stream.write("executed\\n")

    try:
        orchestrator.execute_task("shared-task", record_execution)
    except ValueError:
        outcomes.put("rejected")
    else:
        outcomes.put("completed")
    finally:
        orchestrator.close()


def test_only_one_process_can_execute_the_same_task(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    marker_path = tmp_path / "executions.txt"
    orchestrator = Orchestrator(AgentRegistry(), StateStore(state_path))
    orchestrator.enqueue(
        Task("shared-task", "Shared task"),
        ExecutionPlan("shared-task", (PlanStep("step-1", "Execute once"),)),
    )
    orchestrator.close()

    context = multiprocessing.get_context("spawn")
    barrier = context.Barrier(2)
    outcomes = context.Queue()
    workers = [
        context.Process(
            target=_execute_shared_task,
            args=(str(state_path), str(marker_path), barrier, outcomes),
        )
        for _ in range(2)
    ]

    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=30)

    for worker in workers:
        if worker.is_alive():
            worker.terminate()
            worker.join(timeout=5)
            raise AssertionError("task execution worker did not finish")
        assert worker.exitcode == 0

    assert sorted(outcomes.get(timeout=5) for _ in workers) == ["completed", "rejected"]
    assert marker_path.read_text(encoding="utf-8").splitlines() == ["executed"]
    record = StateStore(state_path).load()["tasks"]["shared-task"]
    assert record["task"]["status"] == "completed"
