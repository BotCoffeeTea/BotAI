"""Tests for shared per-task execution locks."""

import gc
import weakref
from pathlib import Path
from typing import cast

import pytest

from botai.task_locks import lock_for_task


def test_same_resolved_path_and_task_share_lock(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    equivalent_path = tmp_path / "." / "state.json"

    first = lock_for_task(state_path, "task-1")
    second = lock_for_task(equivalent_path, "task-1")

    assert first is second


def test_different_tasks_or_state_paths_use_different_locks(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    other_state_path = tmp_path / "other-state.json"

    first = lock_for_task(state_path, "task-1")

    assert lock_for_task(state_path, "task-2") is not first
    assert lock_for_task(other_state_path, "task-1") is not first


def test_unused_task_lock_is_reclaimed(tmp_path: Path) -> None:
    lock = lock_for_task(tmp_path / "state.json", "temporary-task")
    lock_reference = weakref.ref(lock)

    del lock
    gc.collect()

    assert lock_reference() is None


@pytest.mark.parametrize("task_id", [None, 1, [], "", "   "])
def test_invalid_task_lock_identifier_is_rejected(
    tmp_path: Path, task_id: object
) -> None:
    with pytest.raises(ValueError, match="task_id must be a non-empty string"):
        lock_for_task(tmp_path / "state.json", cast(str, task_id))
