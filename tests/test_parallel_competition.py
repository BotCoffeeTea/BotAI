"""Phase 3 parallel execution, workspace, and candidate tests."""

from pathlib import Path
from threading import Lock

import pytest

from botai.competition import Candidate, CompetitiveSolutionEngine
from botai.models import ExecutionPlan, PlanStep
from botai.parallel import ParallelExecutor
from botai.workspace import WorkspaceManager


def test_parallel_executor_respects_dependencies() -> None:
    plan = ExecutionPlan(
        "task",
        (
            PlanStep("a", "first"),
            PlanStep("b", "second"),
            PlanStep("c", "third", ("a", "b")),
        ),
    )
    finished: set[str] = set()
    lock = Lock()

    def execute(step: PlanStep) -> str:
        if step.id == "c":
            assert {"a", "b"}.issubset(finished)
        with lock:
            finished.add(step.id)
        return step.id.upper()

    assert ParallelExecutor(max_workers=2).run(plan, execute) == {
        "a": "A", "b": "B", "c": "C"
    }


def test_parallel_executor_rejects_invalid_worker_count() -> None:
    with pytest.raises(ValueError, match="at least one"):
        ParallelExecutor(0)


def test_workspace_manager_creates_isolated_task_directories(tmp_path: Path) -> None:
    manager = WorkspaceManager(tmp_path / "workspaces")
    first = manager.create("task-one")
    second = manager.create("task-two")
    assert first != second
    assert first.is_dir() and second.is_dir()


def test_workspace_manager_rejects_path_traversal(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unsupported"):
        WorkspaceManager(tmp_path).create("../outside")


def test_competitive_engine_selects_only_quality_gated_candidate() -> None:
    candidates = (
        Candidate("unsafe", 99, True, security_findings=1),
        Candidate("failing", 100, False),
        Candidate("stable", 90, True),
        Candidate("better", 95, True),
    )
    assert CompetitiveSolutionEngine.choose(candidates).id == "better"


def test_competitive_engine_reports_shared_file_conflicts() -> None:
    candidates = (
        Candidate("alpha", 80, True, changed_paths=("src/a.py", "README.md")),
        Candidate("beta", 85, True, changed_paths=("README.md",)),
    )
    assert CompetitiveSolutionEngine.conflicts(candidates) == {
        "README.md": ("alpha", "beta")
    }


def test_competitive_engine_rejects_all_ineligible_candidates() -> None:
    with pytest.raises(ValueError, match="no candidate"):
        CompetitiveSolutionEngine.choose((Candidate("unsafe", 100, True, 1),))
