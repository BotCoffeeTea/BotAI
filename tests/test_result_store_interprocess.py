"""Cross-process persistence tests for task-agent results."""

from concurrent.futures import ProcessPoolExecutor

from botai.models import TaskAgentResult
from botai.result_store import TaskAgentResultStore


def _append_result_records(args: tuple[str, int]) -> None:
    path, worker = args
    store = TaskAgentResultStore(path)
    for index in range(10):
        store.append(
            TaskAgentResult(
                "task-1",
                "engineer",
                f"worker-{worker}-step-{index}",
                f"response-{worker}-{index}",
            )
        )


def _append_idempotent_result(path: str) -> dict:
    return TaskAgentResultStore(path).append(
        TaskAgentResult(
            "task-1",
            "engineer",
            "shared-step",
            "same cross-process result",
            "2027-01-01T00:00:00+00:00",
        ),
        idempotency_key="shared-cross-process-attempt",
    )


def test_multiple_processes_append_complete_result_records(tmp_path) -> None:
    path = str(tmp_path / "results.jsonl")

    with ProcessPoolExecutor(max_workers=4) as executor:
        list(executor.map(_append_result_records, [(path, worker) for worker in range(4)]))

    records = TaskAgentResultStore(path).list()
    assert len(records) == 40
    assert {
        record["result"]["step_id"] for record in records
    } == {
        f"worker-{worker}-step-{index}"
        for worker in range(4)
        for index in range(10)
    }


def test_idempotency_is_preserved_across_processes(tmp_path) -> None:
    path = str(tmp_path / "results.jsonl")

    with ProcessPoolExecutor(max_workers=4) as executor:
        saved_records = list(executor.map(_append_idempotent_result, [path] * 12))

    assert all(record == saved_records[0] for record in saved_records)
    assert TaskAgentResultStore(path).list() == (saved_records[0],)
