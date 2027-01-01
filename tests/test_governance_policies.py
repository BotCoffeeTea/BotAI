"""Regression tests for repository permissions and quality-gate policies."""

from pathlib import Path

import pytest

from botai import __main__ as cli
from botai.policy import (
    PolicyError,
    load_json,
    validate_permissions_policy,
    validate_quality_gates_policy,
)

ROOT = Path(__file__).resolve().parents[1]
POLICIES = ROOT / "policies"


def test_repository_permissions_policy_is_valid() -> None:
    validate_permissions_policy(load_json(POLICIES / "permissions-policy.json"))


@pytest.mark.parametrize(
    ("section", "value"),
    [
        ("default_token_permissions", None),
        ("default_token_permissions", []),
        ("agent_permissions", "invalid"),
        ("agent_permissions", []),
        ("human_approval_required_for", None),
        ("human_approval_required_for", {}),
    ],
)
def test_permissions_policy_rejects_invalid_section_shapes(section, value) -> None:
    policy = load_json(POLICIES / "permissions-policy.json")
    policy[section] = value
    with pytest.raises(PolicyError):
        validate_permissions_policy(policy)


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        ("default_token_permissions", "contents", "write"),
        ("default_token_permissions", "actions", "write"),
        ("agent_permissions", "may_write_default_branch", True),
        ("agent_permissions", "may_modify_secrets", True),
        ("agent_permissions", "may_change_repository_permissions", True),
        ("agent_permissions", "may_open_pull_requests", False),
    ],
)
def test_permissions_policy_rejects_privilege_escalation(section, key, value) -> None:
    policy = load_json(POLICIES / "permissions-policy.json")
    policy[section][key] = value
    with pytest.raises(PolicyError):
        validate_permissions_policy(policy)


@pytest.mark.parametrize(
    "missing",
    [
        "secret_changes",
        "billing_changes",
        "permission_escalation",
        "destructive_production_actions",
    ],
)
def test_permissions_policy_requires_human_approval_for_protected_actions(missing) -> None:
    policy = load_json(POLICIES / "permissions-policy.json")
    policy["human_approval_required_for"].remove(missing)
    with pytest.raises(PolicyError, match="human_approval_required_for"):
        validate_permissions_policy(policy)


def test_quality_gates_policy_is_valid() -> None:
    validate_quality_gates_policy(load_json(POLICIES / "quality-gates.json"))


@pytest.mark.parametrize(
    "required",
    [None, [], ["unit_tests", "unit_tests"], ["unit_tests", 3], ["  "]],
)
def test_quality_gates_reject_invalid_required_gate_list(required) -> None:
    policy = load_json(POLICIES / "quality-gates.json")
    policy["required"] = required
    with pytest.raises(PolicyError, match="required"):
        validate_quality_gates_policy(policy)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("unresolved_critical_allowed", 1),
        ("unresolved_critical_allowed", True),
        ("unresolved_high_allowed", -1),
        ("unresolved_high_allowed", 0.0),
    ],
)
def test_quality_gates_reject_nonzero_or_invalid_security_thresholds(key, value) -> None:
    policy = load_json(POLICIES / "quality-gates.json")
    policy["security"][key] = value
    with pytest.raises(PolicyError, match=key):
        validate_quality_gates_policy(policy)


def test_quality_gates_require_all_gates_for_release() -> None:
    policy = load_json(POLICIES / "quality-gates.json")
    policy["release_requires_all_gates"] = False
    with pytest.raises(PolicyError, match="release_requires_all_gates"):
        validate_quality_gates_policy(policy)


def test_cli_checks_all_governance_policies(monkeypatch, capsys) -> None:
    monkeypatch.setattr("sys.argv", ["botai", "--check-policy"])
    assert cli.main() == 0
    assert "least-privilege" in capsys.readouterr().out
