"""Load and validate BotAI's safety and budget policy."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class PolicyError(ValueError):
    """Raised when a BotAI policy is invalid."""


def _reject_nonstandard_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant: {value}")


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject ambiguous JSON objects containing repeated keys."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json(path: str | Path) -> dict[str, Any]:
    """Load a strict UTF-8 JSON object without ambiguous duplicate keys."""
    source = Path(path)
    try:
        with source.open(encoding="utf-8") as stream:
            value = json.load(
                stream,
                parse_constant=_reject_nonstandard_constant,
                object_pairs_hook=_reject_duplicate_keys,
            )
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
        raise PolicyError(f"{source} is not valid UTF-8 JSON") from exc
    if not isinstance(value, dict):
        raise PolicyError(f"{source} must contain a JSON object")
    return value


def _require_object(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PolicyError(f"{name} must be an object")
    return value


def validate_budget_policy(policy: dict[str, Any]) -> None:
    """Enforce BotAI's free-only, bounded-execution policy."""
    _require_object(policy, "policy")
    sections = {
        name: _require_object(policy.get(name), f"policy.{name}")
        for name in ("budget", "execution", "ai", "storage", "safety")
    }
    budget, execution, ai, storage, safety = (
        sections[name] for name in ("budget", "execution", "ai", "storage", "safety")
    )

    if budget.get("mode") != "free_only":
        raise PolicyError("budget.mode must be 'free_only'")
    for key in ("allow_paid_services", "allow_billing_activation", "allow_larger_runners"):
        if budget.get(key) is not False:
            raise PolicyError(f"budget.{key} must be false")

    for key in ("max_parallel_tasks", "max_task_runtime_minutes"):
        value = execution.get(key)
        if type(value) is not int or value < 1:
            raise PolicyError(f"execution.{key} must be a positive integer")
    if execution["max_parallel_tasks"] > 4:
        raise PolicyError("execution.max_parallel_tasks must not exceed 4")
    for key in ("max_repair_attempts", "max_evolution_cycles"):
        value = execution.get(key)
        if type(value) is not int or value < 0:
            raise PolicyError(f"execution.{key} must be a non-negative integer")

    if ai.get("paid_fallback") is not False:
        raise PolicyError("ai.paid_fallback must be false")
    if ai.get("require_verified_free_access") is not True:
        raise PolicyError("ai.require_verified_free_access must be true")
    for key in ("max_calls_per_run", "max_retries"):
        value = ai.get(key)
        if type(value) is not int or value < 0:
            raise PolicyError(f"ai.{key} must be a non-negative integer")
    if ai["max_calls_per_run"] < 1:
        raise PolicyError("ai.max_calls_per_run must be positive")
    if ai["max_retries"] != 0:
        raise PolicyError("ai.max_retries must be 0; provider retries are disabled")
    if ai.get("stop_when_quota_exhausted") is not True:
        raise PolicyError("ai.stop_when_quota_exhausted must be true")

    for key in ("use_git_for_persistent_state", "use_artifacts_for_temporary_outputs"):
        if type(storage.get(key)) is not bool:
            raise PolicyError(f"storage.{key} must be a boolean")
    retention = storage.get("artifact_retention_days")
    if type(retention) is not int or retention < 1:
        raise PolicyError("storage.artifact_retention_days must be a positive integer")

    for key in (
        "allow_secret_modification",
        "allow_billing_changes",
        "allow_permission_escalation",
        "allow_production_destructive_actions",
    ):
        if safety.get(key) is not False:
            raise PolicyError(f"safety.{key} must be false")


def validate_permissions_policy(policy: dict[str, Any]) -> None:
    """Enforce least-privilege repository access and human approval boundaries."""
    _require_object(policy, "permissions policy")
    token = _require_object(
        policy.get("default_token_permissions"), "default_token_permissions"
    )
    if token != {"contents": "read", "pull-requests": "read"}:
        raise PolicyError("default_token_permissions must remain read-only")

    agents = _require_object(policy.get("agent_permissions"), "agent_permissions")
    expected = {
        "may_create_feature_branches": True,
        "may_write_feature_branches": True,
        "may_open_pull_requests": True,
        "may_write_default_branch": False,
        "may_modify_secrets": False,
        "may_change_repository_permissions": False,
    }
    for key, required in expected.items():
        if agents.get(key) is not required:
            raise PolicyError(f"agent_permissions.{key} must be {str(required).lower()}")

    approvals = policy.get("human_approval_required_for")
    required_approvals = {
        "secret_changes",
        "billing_changes",
        "permission_escalation",
        "destructive_production_actions",
    }
    if (
        not isinstance(approvals, list)
        or any(not isinstance(item, str) or not item for item in approvals)
        or not required_approvals.issubset(approvals)
    ):
        raise PolicyError("human_approval_required_for must include all protected actions")


def validate_quality_gates_policy(policy: dict[str, Any]) -> None:
    """Validate required quality gates and strict security thresholds."""
    _require_object(policy, "quality gates policy")
    required = policy.get("required")
    if (
        not isinstance(required, list)
        or not required
        or any(not isinstance(item, str) or not item.strip() for item in required)
        or len(required) != len(set(required))
    ):
        raise PolicyError("required must be a non-empty list of unique gate names")

    security = _require_object(policy.get("security"), "security")
    for key in ("unresolved_critical_allowed", "unresolved_high_allowed"):
        value = security.get(key)
        if type(value) is not int or value != 0:
            raise PolicyError(f"security.{key} must be 0")
    if policy.get("release_requires_all_gates") is not True:
        raise PolicyError("release_requires_all_gates must be true")
