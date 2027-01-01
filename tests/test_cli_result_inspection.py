"""Read-only CLI inspection tests for stored task-agent results."""

import json

import pytest

from botai.__main__ import main
from botai.models import TaskAgentResult
from botai.result_store import TaskAgentResultStore


def test_cli_lists_safe_result_metadata_without_response_text(
    tmp_path, monkeypatch, capsys
) -> None:
    path = tmp_path / "results.jsonl"
    store = TaskAgentResultStore(path)
    store.append(
        TaskAgentResult("task-1", "engineer", "step-1", "private generated response"),
        idempotency_key="request-1",
    )
    store.append(TaskAgentResult("task-2", "auditor", "step-2", "another private response"))

    monkeypatch.setattr(
        "sys.argv",
        [
            "botai",
            "--list-agent-results",
            "--result-file",
            str(path),
            "--result-task-id",
            "task-1",
        ],
    )

    assert main() == 0
    output = capsys.readouterr().out
    records = json.loads(output)

    assert len(records) == 1
    assert records[0]["task_id"] == "task-1"
    assert records[0]["role_id"] == "engineer"
    assert records[0]["step_id"] == "step-1"
    assert records[0]["idempotency_key_present"] is True
    assert "response" not in records[0]
    assert "private generated response" not in output


def test_cli_result_filters_can_be_used_without_list_flag(
    tmp_path, monkeypatch, capsys
) -> None:
    path = tmp_path / "results.jsonl"
    store = TaskAgentResultStore(path)
    store.append(TaskAgentResult("task-1", "engineer", "step-1", "Review."))
    store.append(TaskAgentResult("task-1", "auditor", "step-2", "Audit."))

    monkeypatch.setattr(
        "sys.argv",
        ["botai", "--result-file", str(path), "--result-role-id", "auditor"],
    )

    assert main() == 0
    records = json.loads(capsys.readouterr().out)
    assert [record["role_id"] for record in records] == ["auditor"]


def test_cli_missing_result_file_returns_empty_list(tmp_path, monkeypatch, capsys) -> None:
    path = tmp_path / "missing.jsonl"
    monkeypatch.setattr(
        "sys.argv", ["botai", "--list-agent-results", "--result-file", str(path)]
    )

    assert main() == 0
    assert json.loads(capsys.readouterr().out) == []


def test_cli_filters_by_exact_result_record_id(tmp_path, monkeypatch, capsys) -> None:
    path = tmp_path / "results.jsonl"
    store = TaskAgentResultStore(path)
    selected = store.append(
        TaskAgentResult("task-1", "engineer", "step-1", "selected private response")
    )
    store.append(
        TaskAgentResult("task-2", "auditor", "step-2", "unselected private response")
    )

    monkeypatch.setattr(
        "sys.argv",
        ["botai", "--result-file", str(path), "--result-id", selected["record_id"]],
    )

    assert main() == 0
    output = capsys.readouterr().out
    records = json.loads(output)

    assert len(records) == 1
    assert records[0]["record_id"] == selected["record_id"]
    assert records[0]["task_id"] == "task-1"
    assert "selected private response" not in output
    assert "unselected private response" not in output


def test_cli_result_limit_rejects_zero(tmp_path, monkeypatch) -> None:
    path = tmp_path / "results.jsonl"
    monkeypatch.setattr(
        "sys.argv",
        ["botai", "--list-agent-results", "--result-file", str(path), "--result-limit", "0"],
    )

    with pytest.raises(SystemExit) as error:
        main()

    assert error.value.code == 2


@pytest.mark.parametrize(
    "content",
    [
        '{"schema_version":1,"schema_version":1}\n',
        '{"schema_version":2}\n',
    ],
)
def test_cli_reports_corrupt_jsonl_instead_of_returning_partial_results(
    tmp_path, monkeypatch, content: str
) -> None:
    path = tmp_path / "corrupt.jsonl"
    path.write_text(content, encoding="utf-8")
    monkeypatch.setattr(
        "sys.argv", ["botai", "--list-agent-results", "--result-file", str(path)]
    )

    with pytest.raises(SystemExit) as error:
        main()

    assert error.value.code == 2


def test_cli_reports_invalid_utf8_instead_of_returning_partial_results(
    tmp_path, monkeypatch
) -> None:
    path = tmp_path / "invalid-utf8.jsonl"
    path.write_bytes(b"\xff\n")
    monkeypatch.setattr(
        "sys.argv", ["botai", "--list-agent-results", "--result-file", str(path)]
    )

    with pytest.raises(SystemExit) as error:
        main()

    assert error.value.code == 2


def test_cli_combines_result_filters_with_and_semantics(
    tmp_path, monkeypatch, capsys
) -> None:
    path = tmp_path / "results.jsonl"
    store = TaskAgentResultStore(path)
    selected = store.append(
        TaskAgentResult("task-1", "engineer", "step-1", "selected")
    )
    store.append(TaskAgentResult("task-1", "auditor", "step-1", "wrong role"))
    store.append(TaskAgentResult("task-1", "engineer", "step-2", "wrong step"))
    store.append(TaskAgentResult("task-2", "engineer", "step-1", "wrong task"))

    monkeypatch.setattr(
        "sys.argv",
        [
            "botai",
            "--result-file",
            str(path),
            "--result-task-id",
            "task-1",
            "--result-role-id",
            "engineer",
            "--result-step-id",
            "step-1",
        ],
    )

    assert main() == 0
    records = json.loads(capsys.readouterr().out)
    assert [record["record_id"] for record in records] == [selected["record_id"]]


def test_cli_result_limit_returns_newest_matching_metadata(
    tmp_path, monkeypatch, capsys
) -> None:
    path = tmp_path / "results.jsonl"
    store = TaskAgentResultStore(path)
    for index in range(4):
        store.append(
            TaskAgentResult("task-1", "engineer", f"step-{index}", f"private-{index}")
        )

    monkeypatch.setattr(
        "sys.argv",
        [
            "botai",
            "--list-agent-results",
            "--result-file",
            str(path),
            "--result-limit",
            "2",
        ],
    )

    assert main() == 0
    output = capsys.readouterr().out
    records = json.loads(output)
    assert [record["step_id"] for record in records] == ["step-2", "step-3"]
    assert "private-" not in output
