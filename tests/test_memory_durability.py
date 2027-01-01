"""Durability tests for persistent memory writes."""

import os

from botai.memory import PersistentMemory


def test_append_fsyncs_written_record(tmp_path, monkeypatch) -> None:
    synced_descriptors: list[int] = []

    def record_fsync(descriptor: int) -> None:
        synced_descriptors.append(descriptor)

    monkeypatch.setattr(os, "fsync", record_fsync)
    memory = PersistentMemory(tmp_path / "memory.jsonl")

    record = memory.append("task.completed", {"task_id": "task-1"})

    assert len(synced_descriptors) == 1
    assert memory.read_all() == (record,)
