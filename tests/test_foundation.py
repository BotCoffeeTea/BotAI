"""Foundation and governance regression tests."""

import json
from pathlib import Path

import pytest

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


def test_paid_fallback_is_rejected() -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    policy["ai"]["paid_fallback"] = True
    with pytest.raises(PolicyError, match="paid_fallback"):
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


def test_permissions_policy_disallows_default_branch_writes() -> None:
    policy = load_json(ROOT / "policies" / "permissions-policy.json")
    assert policy["agent_permissions"]["may_write_default_branch"] is False
    assert policy["agent_permissions"]["may_modify_secrets"] is False
