"""Failure-path tests for persistent memory durability."""

import os

import pytest

from botai.memory import PersistentMemory


def test_append_propagates_fsync_failure_and_releases_lock(
    tmp_path, monkeypatch
) -> None:
    memory = PersistentMemory(tmp_path / "memory.jsonl")

    def fail_fsync(_descriptor: int) -> None:
        raise OSError("simulated storage sync failure")

    monkeypatch.setattr(os, "fsync", fail_fsync)

    with pytest.raises(OSError, match="simulated storage sync failure"):
        memory.append("task.failed", {"task_id": "task-1"})

    monkeypatch.setattr(os, "fsync", lambda _descriptor: None)
    second_record = memory.append("task.completed", {"task_id": "task-2"})

    records = memory.read_all()
    assert len(records) == 2
    assert records[1] == second_record
