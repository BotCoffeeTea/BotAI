"""Cross-process persistence tests for append-only memory."""

import os
from concurrent.futures import ProcessPoolExecutor

import pytest

from botai.memory import PersistentMemory


def _append_memory_records(args: tuple[str, int]) -> None:
    path, worker = args
    memory = PersistentMemory(path)
    for index in range(10):
        memory.append("worker.record", {"worker": worker, "index": index})


def test_multiple_processes_append_complete_memory_records(tmp_path) -> None:
    path = str(tmp_path / "memory.jsonl")

    with ProcessPoolExecutor(max_workers=4) as executor:
        list(executor.map(_append_memory_records, [(path, worker) for worker in range(4)]))

    records = PersistentMemory(path).read_all()
    assert len(records) == 40
    assert {
        (record["payload"]["worker"], record["payload"]["index"])
        for record in records
    } == {(worker, index) for worker in range(4) for index in range(10)}



@pytest.mark.skipif(os.name == "nt", reason="symlink creation may require Windows privileges")
def test_append_through_symlink_uses_and_preserves_target(tmp_path) -> None:
    target = tmp_path / "memory.jsonl"
    alias = tmp_path / "memory-alias.jsonl"
    target.write_text("", encoding="utf-8")
    alias.symlink_to(target)

    memory = PersistentMemory(alias)
    saved = memory.append("alias.test", {"ok": True})

    assert alias.is_symlink()
    assert target.read_text(encoding="utf-8").count('"event_type": "alias.test"') == 1
    assert PersistentMemory(alias).read_all() == (saved,)
