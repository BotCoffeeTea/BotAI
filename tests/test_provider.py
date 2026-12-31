"""Tests for fail-closed free-only provider access."""

import pytest

from botai.provider import (
    GuardedProvider,
    ProviderAccessError,
    ProviderStatus,
)


class FakeProvider:
    def __init__(self, status: ProviderStatus, response: str = "ok") -> None:
        self.current_status = status
        self.response = response
        self.prompts: list[str] = []

    def status(self) -> ProviderStatus:
        return self.current_status

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.response


def test_guarded_provider_allows_verified_free_call() -> None:
    adapter = FakeProvider(ProviderStatus("mock", True, 3))
    provider = GuardedProvider(adapter, max_calls_per_run=2)
    assert provider.generate("hello") == "ok"
    assert provider.calls_used == 1
    assert adapter.prompts == ["hello"]


@pytest.mark.parametrize(
    "status",
    [
        ProviderStatus("mock", False, 3),
        ProviderStatus("mock", True, 0),
        ProviderStatus("mock", True, 3, paid_fallback_enabled=True),
    ],
)
def test_guarded_provider_fails_closed(status: ProviderStatus) -> None:
    adapter = FakeProvider(status)
    provider = GuardedProvider(adapter, max_calls_per_run=5)
    with pytest.raises(ProviderAccessError):
        provider.generate("hello")
    assert adapter.prompts == []


def test_guarded_provider_enforces_per_run_limit() -> None:
    adapter = FakeProvider(ProviderStatus("mock", True, 10))
    provider = GuardedProvider(adapter, max_calls_per_run=1)
    assert provider.generate("first") == "ok"
    with pytest.raises(ProviderAccessError, match="per-run"):
        provider.generate("second")
    assert len(adapter.prompts) == 1


def test_guarded_provider_counts_failed_dispatch_before_retry() -> None:
    class FailingProvider(FakeProvider):
        def generate(self, prompt: str) -> str:
            self.prompts.append(prompt)
            raise OSError("temporary failure")

    adapter = FailingProvider(ProviderStatus("mock", True, 10))
    provider = GuardedProvider(adapter, max_calls_per_run=1)
    with pytest.raises(OSError):
        provider.generate("hello")
    with pytest.raises(ProviderAccessError, match="per-run"):
        provider.generate("retry")
    assert provider.calls_used == 1


def test_guarded_provider_rejects_empty_prompt_and_response() -> None:
    adapter = FakeProvider(ProviderStatus("mock", True, 2), response=" ")
    provider = GuardedProvider(adapter, max_calls_per_run=2)
    with pytest.raises(ValueError, match="prompt"):
        provider.generate(" ")
    with pytest.raises(ProviderAccessError, match="empty"):
        provider.generate("valid")
