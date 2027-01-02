"""Focused tests for safe CLI task inspection and argument validation."""

import argparse
import json

import pytest

from botai.__main__ import _positive_int, _task_summary, main
from botai.state import StateStore


@pytest.mark.parametrize("value", ["not-a-number", "0", "-3"])
def test_positive_int_rejects_invalid_values(value: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError, match="positive integer"):
        _positive_int(value)


def test_positive_int_accepts_positive_integer() -> None:
    assert _positive_int("12") == 12


@pytest.mark.parametrize(
    ("record", "expected"),
    [
        (None, {"task_id": "broken", "status": "invalid", "step_count": 0,
                "completed_step_count": 0, "failed_step": None, "attempts": 0}),
        ({"task": [], "plan": {}, "execution": {"attempts": True}},
         {"task_id": "broken", "status": "invalid", "step_count": 0,
          "completed_step_count": 0, "failed_step": None, "attempts": 0}),
    ],
)
def test_task_summary_handles_malformed_records(record: object, expected: dict) -> None:
    assert _task_summary("broken", record) == expected


def test_cli_lists_task_summaries_safely(tmp_path, monkeypatch, capsys) -> None:
    path = tmp_path / "state.json"
    StateStore(path).save(
        {
            "tasks": {
                "task-b": {
                    "task": {"status": "completed"},
                    "plan": {"steps": [{"id": "step-1"}]},
                    "execution": {"completed_steps": ["step-1"], "attempts": 2},
                },
                "task-a": None,
            }
        }
    )
    monkeypatch.setattr("sys.argv", ["botai", "--list-tasks", "--state-file", str(path)])

    assert main() == 0
    summaries = json.loads(capsys.readouterr().out)

    assert [item["task_id"] for item in summaries] == ["task-a", "task-b"]
    assert summaries[0]["status"] == "invalid"
    assert summaries[1]["step_count"] == 1
    assert summaries[1]["completed_step_count"] == 1
    assert summaries[1]["attempts"] == 2


def test_cli_inspects_one_task(tmp_path, monkeypatch, capsys) -> None:
    path = tmp_path / "state.json"
    StateStore(path).save(
        {"tasks": {"task-1": {"task": {"status": "running"}, "plan": {}, "execution": {}}}}
    )
    monkeypatch.setattr(
        "sys.argv", ["botai", "--task-id", "task-1", "--state-file", str(path)]
    )

    assert main() == 0
    assert json.loads(capsys.readouterr().out)["task_id"] == "task-1"


@pytest.mark.parametrize(
    ("tasks", "message"),
    [
        ([], "state file 'tasks' field must be an object"),
        ({}, "unknown task: missing"),
    ],
)
def test_cli_rejects_invalid_task_collection_or_unknown_task(
    tmp_path, monkeypatch, tasks: object, message: str
) -> None:
    path = tmp_path / "state.json"
    StateStore(path).save({"tasks": tasks})
    monkeypatch.setattr(
        "sys.argv", ["botai", "--task-id", "missing", "--state-file", str(path)]
    )

    with pytest.raises(SystemExit) as error:
        main()

    assert error.value.code == 2
