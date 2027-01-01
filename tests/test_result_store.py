"""Tests for explicit task-agent result persistence."""

import gc
import json
import os
import weakref
from concurrent.futures import ThreadPoolExecutor

import pytest

from botai.models import TaskAgentResult
from botai.result_store import ResultStoreConflictError, TaskAgentResultStore

def make_result(response: str = "Review passed.") -> TaskAgentResult:
    return TaskAgentResult(
        "task-1", "engineer", "step-1", response, "2027-01-01T00:00:00+00:00"
    )


def test_append_and_read_round_trip(tmp_path) -> None:
    store = TaskAgentResultStore(tmp_path / "results.jsonl")
    saved = store.append(make_result(), idempotency_key="attempt-1")

    assert store.list() == (saved,)
    assert saved["result"] == make_result().to_dict()
    assert saved["schema_version"] == 1


def test_jsonl_round_trip_preserves_unicode_and_embedded_newlines(tmp_path) -> None:
    path = tmp_path / "results.jsonl"
    store = TaskAgentResultStore(path)
    response = "Đánh giá tiếng Việt: ổn định.\\nBước tiếp theo: kiểm thử 🚀"

    saved = store.append(make_result(response))

    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["result"]["response"] == response
    assert store.list() == (saved,)
    assert store.list()[0]["result"]["response"] == response


def test_missing_store_is_empty(tmp_path) -> None:
    assert TaskAgentResultStore(tmp_path / "missing.jsonl").list() == ()


def test_rejects_non_result_and_blank_key(tmp_path) -> None:
    store = TaskAgentResultStore(tmp_path / "results.jsonl")
    with pytest.raises(ValueError, match="TaskAgentResult"):
        store.append({"task_id": "task-1"})  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="idempotency_key"):
        store.append(make_result(), idempotency_key=" ")


def test_idempotent_retry_returns_existing_record(tmp_path) -> None:
    store = TaskAgentResultStore(tmp_path / "results.jsonl")
    first = store.append(make_result(), idempotency_key="same-request")
    second = store.append(make_result(), idempotency_key="same-request")

    assert second == first
    assert len(store.list()) == 1


def test_idempotency_key_conflict_is_rejected(tmp_path) -> None:
    store = TaskAgentResultStore(tmp_path / "results.jsonl")
    store.append(make_result(), idempotency_key="same-request")

    with pytest.raises(ResultStoreConflictError, match="different result"):
        store.append(make_result("Different response."), idempotency_key="same-request")


def test_filters_by_task_role_and_step(tmp_path) -> None:
    store = TaskAgentResultStore(tmp_path / "results.jsonl")
    store.append(make_result())
    store.append(
        TaskAgentResult("task-2", "auditor", "step-2", "Independent review.")
    )

    assert len(store.list(task_id="task-1")) == 1
    assert len(store.list(role_id="auditor")) == 1
    assert len(store.list(step_id="missing")) == 0


def test_filters_by_record_id(tmp_path) -> None:
    store = TaskAgentResultStore(tmp_path / "results.jsonl")
    first = store.append(make_result())
    store.append(TaskAgentResult("task-2", "auditor", "step-2", "Independent review."))

    assert store.list(record_id=first["record_id"]) == (first,)
    assert store.list(record_id="missing") == ()


def test_limit_returns_newest_matching_records_in_file_order(tmp_path) -> None:
    store = TaskAgentResultStore(tmp_path / "results.jsonl")
    for index in range(5):
        store.append(
            TaskAgentResult("task-1", "engineer", f"step-{index}", f"Response {index}")
        )

    records = store.list(limit=2)

    assert [record["result"]["step_id"] for record in records] == ["step-3", "step-4"]


def test_limit_does_not_hide_corrupt_older_records(tmp_path) -> None:
    path = tmp_path / "results.jsonl"
    store = TaskAgentResultStore(path)
    store.append(make_result("older"))
    store.append(make_result("newest"))
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("{invalid json}\\n" + lines[1] + "\\n", encoding="utf-8")

    with pytest.raises(ValueError, match="line 1"):
        store.list(limit=1)
    with pytest.raises(ValueError, match="line 1"):
        store.list_metadata(limit=1)


@pytest.mark.parametrize("limit", [0, -1, True, 1.5])
def test_limit_must_be_positive_integer(tmp_path, limit) -> None:
    store = TaskAgentResultStore(tmp_path / "results.jsonl")

    with pytest.raises(ValueError, match="positive integer"):
        store.list(limit=limit)


@pytest.mark.parametrize(
    "content",
    [
        '{"schema_version":1,"schema_version":1}',
        '{"schema_version":2}',
        '{"schema_version":1,"record_id":"bad","idempotency_key":null,'
        '"stored_at":"2027-01-01T00:00:00+00:00","result":{}}',
        '{"schema_version":1,"record_id":"00000000-0000-0000-0000-000000000000",'
        '"idempotency_key":null,"stored_at":"2027-01-01T00:00:00",'
        '"result":{"task_id":"task-1","role_id":"engineer","step_id":"step-1",'
        '"response":"ok","generated_at":"2027-01-01T00:00:00+00:00"}}',
    ],
)
def test_rejects_invalid_records(tmp_path, content: str) -> None:
    path = tmp_path / "results.jsonl"
    path.write_text(content + "\\n", encoding="utf-8")

    with pytest.raises(ValueError, match="line 1"):
        TaskAgentResultStore(path).list()
    with pytest.raises(ValueError, match="line 1"):
        TaskAgentResultStore(path).list_metadata()


def test_rejects_invalid_utf8(tmp_path) -> None:
    path = tmp_path / "results.jsonl"
    path.write_bytes(b"\\xff\\n")

    with pytest.raises(ValueError, match="UTF-8"):
        TaskAgentResultStore(path).list()
    with pytest.raises(ValueError, match="UTF-8"):
        TaskAgentResultStore(path).list_metadata()


def test_record_schema_contract(tmp_path) -> None:
    schema_path = __import__("pathlib").Path(__file__).parents[1] / "schemas" / (
        "task-agent-result-record.schema.json"
    )
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {
        "schema_version", "record_id", "idempotency_key", "stored_at", "result"
    }
    assert schema["properties"]["schema_version"]["const"] == 1


def test_list_metadata_excludes_generated_response_text(tmp_path) -> None:
    store = TaskAgentResultStore(tmp_path / "results.jsonl")
    saved = store.append(
        make_result("private response must not escape metadata inspection"),
        idempotency_key="metadata-test",
    )

    metadata = store.list_metadata(record_id=saved["record_id"])

    assert metadata == (
        {
            "record_id": saved["record_id"],
            "task_id": "task-1",
            "role_id": "engineer",
            "step_id": "step-1",
            "generated_at": "2027-01-01T00:00:00+00:00",
            "stored_at": saved["stored_at"],
            "idempotency_key_present": True,
        },
    )
    assert "response" not in metadata[0]
    assert "private response" not in repr(metadata)


def test_list_metadata_applies_combined_filters(tmp_path) -> None:
    store = TaskAgentResultStore(tmp_path / "results.jsonl")
    selected = store.append(
        TaskAgentResult("task-1", "engineer", "step-1", "selected")
    )
    store.append(TaskAgentResult("task-1", "auditor", "step-1", "wrong role"))
    store.append(TaskAgentResult("task-1", "engineer", "step-2", "wrong step"))
    store.append(TaskAgentResult("task-2", "engineer", "step-1", "wrong task"))

    metadata = store.list_metadata(
        task_id="task-1",
        role_id="engineer",
        step_id="step-1",
    )

    assert [item["record_id"] for item in metadata] == [selected["record_id"]]


def test_list_metadata_limit_keeps_newest_matching_records(tmp_path) -> None:
    store = TaskAgentResultStore(tmp_path / "results.jsonl")
    for index in range(4):
        store.append(
            TaskAgentResult("task-1", "engineer", f"step-{index}", f"response-{index}")
        )

    metadata = store.list_metadata(task_id="task-1", limit=2)

    assert [item["step_id"] for item in metadata] == ["step-2", "step-3"]
    assert all("response" not in item for item in metadata)


def test_read_rejects_corruption_after_valid_record_without_returning_partial_data(
    tmp_path,
) -> None:
    path = tmp_path / "results.jsonl"
    store = TaskAgentResultStore(path)
    store.append(make_result("valid record"))
    with path.open("a", encoding="utf-8") as stream:
        stream.write('{"schema_version":2}\\n')

    with pytest.raises(ValueError, match="line 2"):
        store.list()
    with pytest.raises(ValueError, match="line 2"):
        store.list_metadata()


def test_rejects_duplicate_keys_inside_nested_result(tmp_path) -> None:
    path = tmp_path / "results.jsonl"
    store = TaskAgentResultStore(path)
    saved = store.append(make_result())
    encoded = json.dumps(saved)
    encoded = encoded.replace(
        '"task_id": "task-1"',
        '"task_id": "task-1", "task_id": "shadowed"',
        1,
    )
    path.write_text(encoded + "\\n", encoding="utf-8")

    with pytest.raises(ValueError, match="line 1"):
        store.list()


def test_concurrent_idempotent_appends_from_separate_store_instances(tmp_path) -> None:
    path = tmp_path / "results.jsonl"

    def append_same_result(_: int) -> dict:
        return TaskAgentResultStore(path).append(
            make_result(), idempotency_key="concurrent-attempt"
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        saved_records = list(executor.map(append_same_result, range(32)))

    assert all(record == saved_records[0] for record in saved_records)
    assert TaskAgentResultStore(path).list() == (saved_records[0],)


def test_concurrent_appends_preserve_all_jsonl_records(tmp_path) -> None:
    path = tmp_path / "results.jsonl"

    def append_distinct_result(index: int) -> None:
        TaskAgentResultStore(path).append(
            TaskAgentResult("task-1", "engineer", f"step-{index}", f"response-{index}")
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(append_distinct_result, range(32)))

    records = TaskAgentResultStore(path).list()

    assert len(records) == 32
    assert {record["result"]["step_id"] for record in records} == {
        f"step-{index}" for index in range(32)
    }


def test_concurrent_reads_and_appends_preserve_valid_result_records(tmp_path) -> None:
    path = tmp_path / "results.jsonl"
    initial = TaskAgentResultStore(path)
    initial.append(make_result("initial"))

    def append_result(index: int) -> None:
        TaskAgentResultStore(path).append(
            TaskAgentResult("task-1", "engineer", f"step-{index}", f"response-{index}")
        )

    def read_results(_: int) -> None:
        records = TaskAgentResultStore(path).list()
        assert all(record["result"]["task_id"] == "task-1" for record in records)

    with ThreadPoolExecutor(max_workers=8) as executor:
        writers = [executor.submit(append_result, index) for index in range(64)]
        readers = [executor.submit(read_results, index) for index in range(64)]
        for future in writers + readers:
            future.result()

    records = TaskAgentResultStore(path).list()
    assert len(records) == 65
    assert {record["result"]["step_id"] for record in records[1:]} == {
        f"step-{index}" for index in range(64)
    }


def test_result_store_releases_unused_path_lock(tmp_path) -> None:
    path = tmp_path / "temporary-results.jsonl"
    store = TaskAgentResultStore(path)
    lock_ref = weakref.ref(store._lock)

    del store
    gc.collect()

    assert lock_ref() is None


@pytest.mark.skipif(
    os.name == "nt", reason="symlink creation may require Windows privileges"
)
def test_append_through_symlink_uses_and_preserves_target(tmp_path) -> None:
    target = tmp_path / "results.jsonl"
    alias = tmp_path / "results-alias.jsonl"
    target.write_text("", encoding="utf-8")
    alias.symlink_to(target)

    store = TaskAgentResultStore(alias)
    saved = store.append(make_result("symlink target"))

    assert alias.is_symlink()
    assert target.read_text(encoding="utf-8").count('"record_id"') == 1
    assert TaskAgentResultStore(alias).list() == (saved,)
