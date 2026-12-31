"""Construct opt-in providers from BotAI's validated runtime policy."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from botai.policy import validate_budget_policy
from botai.provider import GuardedProvider


def build_groq_provider(
    policy: dict[str, Any],
    *,
    api_key: str,
    model: str,
    free_access_confirmed: bool,
    opener: Callable[..., Any] | None = None,
) -> GuardedProvider:
    """Build an explicitly requested Groq adapter using the policy call ceiling.

    This function performs no environment lookup, network request, or secret
    retrieval. The caller must provide credentials and explicitly attest that
    the account is on an eligible free plan. Both the adapter and outer guard
    receive the same validated per-run ceiling from the policy.
    """
    validate_budget_policy(policy)
    max_calls = policy["ai"]["max_calls_per_run"]

    from botai.groq_provider import GroqFreeAdapter

    adapter_options: dict[str, Any] = {
        "api_key": api_key,
        "model": model,
        "free_access_confirmed": free_access_confirmed,
        "max_requests": max_calls,
    }
    if opener is not None:
        adapter_options["opener"] = opener

    adapter = GroqFreeAdapter(**adapter_options)
    return GuardedProvider(adapter, max_calls_per_run=max_calls)
