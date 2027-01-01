"""Failure-path tests for task-agent result store durability."""

import os

import pytest

from botai.models import TaskAgentResult
from botai.result_store import TaskAgentResultStore


def make_result(step_id: str) -> TaskAgentResult:
    return TaskAgentResult(
        "task-1", "engineer", step_id, f"Response for {step_id}",
        "2027-01-01T00:00:00+00:00",
    )


def test_append_propagates_fsync_failure_and_releases_lock(
    tmp_path, monkeypatch
) -> None:
    store = TaskAgentResultStore(tmp_path / "results.jsonl")

    def fail_fsync(_descriptor: int) -> None:
        raise OSError("simulated storage sync failure")

    monkeypatch.setattr(os, "fsync", fail_fsync)

    with pytest.raises(OSError, match="simulated storage sync failure"):
        store.append(make_result("step-1"))

    monkeypatch.setattr(os, "fsync", lambda _descriptor: None)
    second_record = store.append(make_result("step-2"))

    records = store.list()
    assert len(records) == 2
    assert records[1] == second_record
