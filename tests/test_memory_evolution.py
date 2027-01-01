"""Tests for persistent event memory and evolution evaluation."""

import gc
import json
import weakref
from concurrent.futures import ThreadPoolExecutor

import pytest

from botai.evolution import Direction, EvolutionDecision, EvolutionEvaluator, Metric
from botai.memory import PersistentMemory


def test_memory_appends_and_reads_structured_events(tmp_path) -> None:
    memory = PersistentMemory(tmp_path / "state" / "events.jsonl")
    memory.append("task.completed", {"task_id": "task-1", "result": "ok"})
    memory.append("quality.passed", {"task_id": "task-1"})
    records = memory.read_all()
    assert len(records) == 2
    assert records[0]["event_type"] == "task.completed"
    assert records[1]["payload"] == {"task_id": "task-1"}


def test_memory_missing_file_is_empty(tmp_path) -> None:
    assert PersistentMemory(tmp_path / "missing.jsonl").read_all() == ()


def test_memory_rejects_corrupt_records(tmp_path) -> None:
    path = tmp_path / "events.jsonl"
    path.write_text("{bad json}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        PersistentMemory(path).read_all()


def test_evolution_recommends_validated_improvement() -> None:
    result = EvolutionEvaluator().evaluate(
        Metric("success_rate", 0.8),
        Metric("success_rate", 0.9),
        checks_passed=True,
        minimum_improvement=0.05,
    )
    assert result.recommended
    assert result.improvement == pytest.approx(0.1)


def test_evolution_blocks_failed_validation_and_regression() -> None:
    evaluator = EvolutionEvaluator()
    failed = evaluator.evaluate(
        Metric("latency", 100, Direction.LOWER),
        Metric("latency", 80, Direction.LOWER),
        checks_passed=False,
    )
    regression = evaluator.evaluate(
        Metric("success_rate", 0.9),
        Metric("success_rate", 0.8),
        checks_passed=True,
    )
    assert not failed.recommended
    assert not regression.recommended


def test_evolution_rejects_incomparable_metrics() -> None:
    with pytest.raises(ValueError):
        EvolutionEvaluator().evaluate(
            Metric("quality", 1),
            Metric("latency", 2),
            checks_passed=True,
        )


@pytest.mark.parametrize("event_type", [None, 1, "", "   "])
def test_memory_rejects_invalid_event_type_on_append(tmp_path, event_type) -> None:
    memory = PersistentMemory(tmp_path / "events.jsonl")
    with pytest.raises(ValueError, match="event_type"):
        memory.append(event_type, {})


@pytest.mark.parametrize("payload", [None, [], "text", 1])
def test_memory_rejects_non_object_payload_on_append(tmp_path, payload) -> None:
    memory = PersistentMemory(tmp_path / "events.jsonl")
    with pytest.raises(ValueError, match="payload"):
        memory.append("task.completed", payload)


def test_memory_rejects_non_json_payload_without_writing(tmp_path) -> None:
    path = tmp_path / "events.jsonl"
    memory = PersistentMemory(path)
    with pytest.raises(ValueError, match="valid JSON"):
        memory.append("task.completed", {"invalid": object()})
    assert not path.exists()


def test_memory_rejects_invalid_utf8(tmp_path) -> None:
    path = tmp_path / "events.jsonl"
    path.write_bytes(b"\xff\xfe\n")
    with pytest.raises(ValueError, match="UTF-8"):
        PersistentMemory(path).read_all()


@pytest.mark.parametrize(
    "record",
    [
        {"timestamp": "not-a-date", "event_type": "task.done", "payload": {}},
        {"timestamp": 123, "event_type": "task.done", "payload": {}},
        {"timestamp": "2027-01-01T00:00:00+00:00", "event_type": " ", "payload": {}},
        {"timestamp": "2027-01-01T00:00:00+00:00", "event_type": "task.done", "payload": []},
    ],
)
def test_memory_rejects_invalid_record_fields(tmp_path, record) -> None:
    path = tmp_path / "events.jsonl"
    path.write_text(json.dumps(record) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        PersistentMemory(path).read_all()


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_memory_rejects_nonstandard_json_constants(tmp_path, constant) -> None:
    path = tmp_path / "events.jsonl"
    path.write_text(
        '{"timestamp":"2027-01-01T00:00:00+00:00",'
        '"event_type":"task.done","payload":{"value":' + constant + '}}\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="line 1"):
        PersistentMemory(path).read_all()


@pytest.mark.parametrize("timestamp", ["2027-01-01T00:00:00", "2027-01-01"])
def test_memory_rejects_timezone_naive_timestamps(tmp_path, timestamp) -> None:
    path = tmp_path / "events.jsonl"
    record = {"timestamp": timestamp, "event_type": "task.done", "payload": {}}
    path.write_text(json.dumps(record) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="timezone required"):
        PersistentMemory(path).read_all()


def test_memory_accepts_timezone_aware_timestamp(tmp_path) -> None:
    path = tmp_path / "events.jsonl"
    record = {
        "timestamp": "2027-01-01T00:00:00+07:00",
        "event_type": "task.done",
        "payload": {},
    }
    path.write_text(json.dumps(record) + "\n", encoding="utf-8")
    assert PersistentMemory(path).read_all() == (record,)


@pytest.mark.parametrize(
    "raw_record",
    [
        '{"timestamp":"2027-01-01T00:00:00+00:00",'
        '"event_type":"task.done","event_type":"task.failed","payload":{}}',
        '{"timestamp":"2027-01-01T00:00:00+00:00",'
        '"event_type":"task.done","payload":{"state":1,"state":2}}',
    ],
)
def test_memory_rejects_duplicate_json_keys(tmp_path, raw_record: str) -> None:
    path = tmp_path / "events.jsonl"
    path.write_text(raw_record + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="line 1"):
        PersistentMemory(path).read_all()


@pytest.mark.parametrize(
    "payload",
    [
        {1: "numeric key"},
        {"nested": {True: "boolean key"}},
        {1: "numeric key", "1": "string key"},
    ],
)
def test_memory_rejects_non_string_object_keys_without_writing(tmp_path, payload) -> None:
    path = tmp_path / "events.jsonl"
    memory = PersistentMemory(path)

    with pytest.raises(ValueError, match="keys must be strings"):
        memory.append("task.completed", payload)

    assert not path.exists()


@pytest.mark.parametrize("name", [None, 1, "", "   "])
def test_metric_rejects_invalid_names(name) -> None:
    with pytest.raises(ValueError, match="metric name"):
        Metric(name, 1.0)


@pytest.mark.parametrize("value", [True, False, "1", float("nan"), float("inf"), -float("inf")])
def test_metric_rejects_non_finite_or_non_numeric_values(value) -> None:
    with pytest.raises(ValueError, match="finite number"):
        Metric("quality", value)


@pytest.mark.parametrize("direction", ["higher", None, 1])
def test_metric_rejects_invalid_direction(direction) -> None:
    with pytest.raises(ValueError, match="Direction"):
        Metric("quality", 1.0, direction)


@pytest.mark.parametrize(
    "minimum", [True, -1, float("nan"), float("inf"), -float("inf"), "0.1"]
)
def test_evolution_rejects_invalid_improvement_threshold(minimum) -> None:
    with pytest.raises(ValueError, match="finite non-negative"):
        EvolutionEvaluator().evaluate(
            Metric("quality", 1.0),
            Metric("quality", 2.0),
            checks_passed=True,
            minimum_improvement=minimum,
        )


@pytest.mark.parametrize("checks_passed", [0, 1, None, "yes"])
def test_evolution_requires_boolean_validation_result(checks_passed) -> None:
    with pytest.raises(ValueError, match="checks_passed"):
        EvolutionEvaluator().evaluate(
            Metric("quality", 1.0),
            Metric("quality", 2.0),
            checks_passed=checks_passed,
        )


@pytest.mark.parametrize(
    "baseline,candidate",
    [(None, Metric("quality", 2.0)), (Metric("quality", 1.0), None)],
)
def test_evolution_rejects_non_metric_inputs(baseline, candidate) -> None:
    with pytest.raises(ValueError, match="Metric instances"):
        EvolutionEvaluator().evaluate(baseline, candidate, checks_passed=True)


@pytest.mark.parametrize(
    "baseline,candidate,direction",
    [
        (-1e308, 1e308, Direction.HIGHER),
        (1e308, -1e308, Direction.LOWER),
    ],
)
def test_evolution_rejects_overflowed_improvement(baseline, candidate, direction) -> None:
    with pytest.raises(ValueError, match="computed improvement must be finite"):
        EvolutionEvaluator().evaluate(
            Metric("quality", baseline, direction),
            Metric("quality", candidate, direction),
            checks_passed=True,
        )


@pytest.mark.parametrize("recommended", [0, 1, None, "yes"])
def test_evolution_decision_requires_boolean_recommendation(recommended) -> None:
    with pytest.raises(ValueError, match="recommended"):
        EvolutionDecision(recommended, 0.1, ("candidate improved",))


@pytest.mark.parametrize("improvement", [True, "0.1", float("nan"), float("inf"), -float("inf")])
def test_evolution_decision_requires_finite_numeric_improvement(improvement) -> None:
    with pytest.raises(ValueError, match="improvement"):
        EvolutionDecision(True, improvement, ("candidate improved",))


@pytest.mark.parametrize(
    "reasons",
    [None, [], (), ("",), ("valid", "  "), (1,)],
)
def test_evolution_decision_requires_non_empty_reason_strings(reasons) -> None:
    with pytest.raises(ValueError, match="reasons"):
        EvolutionDecision(True, 0.1, reasons)


def test_evolution_decision_accepts_valid_record() -> None:
    decision = EvolutionDecision(False, 0.0, ("validation did not pass",))
    assert decision.recommended is False
    assert decision.improvement == 0.0



def test_memory_concurrent_appends_preserve_all_jsonl_records(tmp_path) -> None:
    path = tmp_path / "events.jsonl"

    def append_event(index: int) -> None:
        PersistentMemory(path).append(
            "task.completed", {"task_id": f"task-{index}", "index": index}
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(append_event, range(64)))

    records = PersistentMemory(path).read_all()

    assert len(records) == 64
    assert {record["payload"]["task_id"] for record in records} == {
        f"task-{index}" for index in range(64)
    }


def test_memory_concurrent_reads_and_appends_remain_valid(tmp_path) -> None:
    path = tmp_path / "events.jsonl"
    memory = PersistentMemory(path)
    memory.append("task.started", {"index": -1})

    def append_event(index: int) -> None:
        PersistentMemory(path).append("task.completed", {"index": index})

    def read_events(_: int) -> None:
        records = PersistentMemory(path).read_all()
        assert all(isinstance(record["payload"], dict) for record in records)

    with ThreadPoolExecutor(max_workers=8) as executor:
        writers = [executor.submit(append_event, index) for index in range(64)]
        readers = [executor.submit(read_events, index) for index in range(64)]
        for future in writers + readers:
            future.result()

    assert len(memory.read_all()) == 65


def test_memory_releases_unused_path_lock(tmp_path) -> None:
    path = tmp_path / "temporary-events.jsonl"
    memory = PersistentMemory(path)
    lock_ref = weakref.ref(memory._lock)

    del memory
    gc.collect()

    assert lock_ref() is None
