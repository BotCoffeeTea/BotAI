"""Additional malformed-policy regression tests."""

from pathlib import Path

import pytest

from botai.policy import PolicyError, load_json, validate_budget_policy

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("section", ["budget", "ai", "safety"])
@pytest.mark.parametrize("invalid_value", [None, [], "invalid", 7])
def test_policy_rejects_non_object_sections(section, invalid_value) -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    policy[section] = invalid_value

    with pytest.raises(PolicyError, match=rf"policy\\.{section} must be an object"):
        validate_budget_policy(policy)


@pytest.mark.parametrize("invalid_policy", [None, [], "invalid", 7])
def test_policy_rejects_non_object_root(invalid_policy) -> None:
    with pytest.raises(PolicyError, match="policy must be a JSON object"):
        validate_budget_policy(invalid_policy)
