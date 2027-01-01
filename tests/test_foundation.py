"""Foundation and governance regression tests."""

import json
from pathlib import Path

import pytest

from botai import __main__ as cli
from botai.policy import PolicyError, load_json, validate_budget_policy

ROOT = Path(__file__).resolve().parents[1]


def test_all_json_schemas_are_valid_json() -> None:
    schema_files = sorted((ROOT / "schemas").glob("*.schema.json"))
    assert len(schema_files) == 5
    for path in schema_files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload.get("$schema", "").endswith("2020-12/schema")
        assert payload.get("type") == "object"


def test_free_only_budget_policy_is_valid() -> None:
    validate_budget_policy(load_json(ROOT / "policies" / "budget-policy.json"))


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_policy_loader_rejects_nonstandard_json_constants(tmp_path, constant) -> None:
    path = tmp_path / "policy.json"
    path.write_text('{"value":' + constant + '}', encoding="utf-8")
    with pytest.raises(PolicyError, match="not valid UTF-8 JSON"):
        load_json(path)


@pytest.mark.parametrize(
    "document",
    [
        '{"mode":"free_only","mode":"paid"}',
        '{"budget":{"mode":"free_only","mode":"paid"}}',
    ],
)
def test_policy_loader_rejects_duplicate_keys_at_any_depth(tmp_path, document) -> None:
    path = tmp_path / "policy.json"
    path.write_text(document, encoding="utf-8")

    with pytest.raises(PolicyError, match="not valid UTF-8 JSON"):
        load_json(path)


def test_policy_loader_rejects_malformed_json(tmp_path) -> None:
    path = tmp_path / "policy.json"
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(PolicyError, match="not valid UTF-8 JSON"):
        load_json(path)


def test_policy_loader_rejects_invalid_utf8(tmp_path) -> None:
    path = tmp_path / "policy.json"
    path.write_bytes(bytes([255, 254]))
    with pytest.raises(PolicyError, match="not valid UTF-8 JSON"):
        load_json(path)


def test_policy_loader_requires_object_root(tmp_path) -> None:
    path = tmp_path / "policy.json"
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(PolicyError, match="JSON object"):
        load_json(path)


def test_paid_fallback_is_rejected() -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    policy["ai"]["paid_fallback"] = True
    with pytest.raises(PolicyError, match="paid_fallback"):
        validate_budget_policy(policy)


def test_provider_retries_are_rejected() -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    policy["ai"]["max_retries"] = 1
    with pytest.raises(PolicyError, match="max_retries"):
        validate_budget_policy(policy)


def test_invalid_ai_call_budget_is_rejected() -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    policy["ai"]["max_calls_per_run"] = True
    with pytest.raises(PolicyError, match="max_calls_per_run"):
        validate_budget_policy(policy)


def test_unverified_free_access_policy_is_rejected() -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    policy["ai"]["require_verified_free_access"] = False
    with pytest.raises(PolicyError, match="require_verified_free_access"):
        validate_budget_policy(policy)


def test_billing_activation_is_rejected() -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    policy["budget"]["allow_billing_activation"] = True
    with pytest.raises(PolicyError, match="allow_billing_activation"):
        validate_budget_policy(policy)


def test_unsafe_secret_modification_is_rejected() -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    policy["safety"]["allow_secret_modification"] = True
    with pytest.raises(PolicyError, match="allow_secret_modification"):
        validate_budget_policy(policy)


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        ("execution", "max_parallel_tasks", 0),
        ("execution", "max_parallel_tasks", 5),
        ("execution", "max_parallel_tasks", True),
        ("execution", "max_task_runtime_minutes", -1),
        ("execution", "max_task_runtime_minutes", 1.5),
        ("execution", "max_repair_attempts", -1),
        ("execution", "max_evolution_cycles", False),
        ("storage", "use_git_for_persistent_state", "yes"),
        ("storage", "use_artifacts_for_temporary_outputs", 1),
        ("storage", "artifact_retention_days", 0),
        ("storage", "artifact_retention_days", True),
    ],
)
def test_invalid_execution_and_storage_policy_values_are_rejected(
    section: str, key: str, value: object
) -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    policy[section][key] = value
    with pytest.raises(PolicyError, match=f"{section}.{key}"):
        validate_budget_policy(policy)


@pytest.mark.parametrize("section", ["execution", "storage"])
def test_policy_requires_execution_and_storage_sections(section: str) -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    del policy[section]
    with pytest.raises(PolicyError, match=f"policy.{section}"):
        validate_budget_policy(policy)


def test_permissions_policy_disallows_default_branch_writes() -> None:
    policy = load_json(ROOT / "policies" / "permissions-policy.json")
    assert policy["agent_permissions"]["may_write_default_branch"] is False
    assert policy["agent_permissions"]["may_modify_secrets"] is False


def test_cli_lists_safe_task_summaries(tmp_path: Path, monkeypatch, capsys) -> None:
    state_file = tmp_path / "state.json"
    state_file.write_text(
        json.dumps({
            "tasks": {
                "task-b": {
                    "task": {"status": "failed", "title": "do not print title"},
                    "plan": {"steps": [{"id": "a"}, {"id": "b"}]},
                    "execution": {
                        "completed_steps": ["a"],
                        "failed_step": "b",
                        "attempts": 2,
                    },
                }
            }
        }),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "sys.argv", ["botai", "--list-tasks", "--state-file", str(state_file)]
    )

    assert cli.main() == 0
    output = capsys.readouterr().out
    assert '"task_id": "task-b"' in output
    assert '"completed_step_count": 1' in output
    assert '"failed_step": "b"' in output
    assert "do not print title" not in output


def test_cli_inspects_one_task(tmp_path: Path, monkeypatch, capsys) -> None:
    state_file = tmp_path / "state.json"
    state_file.write_text(
        json.dumps({"tasks": {"task-a": {"task": {"status": "completed"}}}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "sys.argv", ["botai", "--task-id", "task-a", "--state-file", str(state_file)]
    )

    assert cli.main() == 0
    assert '"status": "completed"' in capsys.readouterr().out


def test_cli_lists_malformed_records_without_crashing(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    state_file = tmp_path / "state.json"
    state_file.write_text(
        json.dumps({"tasks": {"broken": None, "partial": {"task": "invalid"}}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "sys.argv", ["botai", "--list-tasks", "--state-file", str(state_file)]
    )

    assert cli.main() == 0
    output = capsys.readouterr().out
    assert '"task_id": "broken"' in output
    assert '"task_id": "partial"' in output
    assert output.count('"status": "invalid"') == 2


def test_cli_rejects_invalid_state_json_cleanly(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    state_file = tmp_path / "state.json"
    state_file.write_text("{invalid", encoding="utf-8")
    monkeypatch.setattr(
        "sys.argv", ["botai", "--list-tasks", "--state-file", str(state_file)]
    )

    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    assert "cannot read state file" in capsys.readouterr().err
