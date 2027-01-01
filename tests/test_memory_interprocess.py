"""Cross-process persistence tests for append-only memory."""

from concurrent.futures import ProcessPoolExecutor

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
