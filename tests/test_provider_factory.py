"""Tests for policy-bound provider construction without network access."""

import json
from pathlib import Path

import pytest

from botai.policy import PolicyError, load_json
from botai.provider import ProviderAccessError
from botai.provider_factory import build_groq_provider

ROOT = Path(__file__).resolve().parents[1]


class FakeResponse:
    headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, _size=-1):
        return json.dumps(
            {"choices": [{"message": {"content": "ok"}}]}
        ).encode()


def test_factory_applies_policy_budget_to_adapter_and_guard() -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    policy["ai"]["max_calls_per_run"] = 2
    calls = 0

    def opener(*_args, **_kwargs):
        nonlocal calls
        calls += 1
        return FakeResponse()

    provider = build_groq_provider(
        policy,
        api_key="test-secret",
        model="test-model",
        free_access_confirmed=True,
        opener=opener,
    )

    assert provider.max_calls_per_run == 2
    assert provider.adapter.max_requests == 2
    assert provider.generate("first") == "ok"
    assert provider.generate("second") == "ok"
    with pytest.raises(ProviderAccessError, match="per-run"):
        provider.generate("third")
    assert calls == 2


def test_factory_rejects_invalid_policy_before_provider_creation() -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    policy["ai"]["max_retries"] = 1

    with pytest.raises(PolicyError, match="max_retries"):
        build_groq_provider(
            policy,
            api_key="test-secret",
            model="test-model",
            free_access_confirmed=True,
            opener=lambda *_args, **_kwargs: FakeResponse(),
        )


def test_factory_requires_explicit_free_access_attestation() -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")

    provider = build_groq_provider(
        policy,
        api_key="test-secret",
        model="test-model",
        free_access_confirmed=False,
        opener=lambda *_args, **_kwargs: FakeResponse(),
    )

    with pytest.raises(ProviderAccessError, match="not been explicitly confirmed"):
        provider.generate("hello")
