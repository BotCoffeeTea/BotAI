"""Load and validate BotAI's safety and budget policy."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class PolicyError(ValueError):
    """Raised when a BotAI policy is invalid."""


def load_json(path: str | Path) -> dict[str, Any]:
    """Load a JSON object from disk."""
    with Path(path).open(encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise PolicyError(f"{path} must contain a JSON object")
    return value


def validate_budget_policy(policy: dict[str, Any]) -> None:
    """Enforce the non-negotiable free-only execution policy."""
    budget = policy.get("budget", {})
    ai = policy.get("ai", {})
    safety = policy.get("safety", {})
    if budget.get("mode") != "free_only":
        raise PolicyError("budget.mode must be 'free_only'")
    for key in ("allow_paid_services", "allow_billing_activation", "allow_larger_runners"):
        if budget.get(key) is not False:
            raise PolicyError(f"budget.{key} must be false")
    if ai.get("paid_fallback") is not False:
        raise PolicyError("ai.paid_fallback must be false")
    if ai.get("stop_when_quota_exhausted") is not True:
        raise PolicyError("ai.stop_when_quota_exhausted must be true")
    for key in (
        "allow_secret_modification",
        "allow_billing_changes",
        "allow_permission_escalation",
        "allow_production_destructive_actions",
    ):
        if safety.get(key) is not False:
            raise PolicyError(f"safety.{key} must be false")
