"""Fail-closed provider contracts and free-quota guarded inference."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


class ProviderAccessError(RuntimeError):
    """Raised when provider access cannot be proven safe and free."""


@dataclass(frozen=True, slots=True)
class ProviderStatus:
    """Provider-reported access facts required before an inference call."""

    provider_id: str
    free_access_verified: bool
    quota_remaining: int
    paid_fallback_enabled: bool = False

    def __post_init__(self) -> None:
        if not self.provider_id.strip():
            raise ValueError("provider_id must be non-empty")
        if self.quota_remaining < 0:
            raise ValueError("quota_remaining must be non-negative")


@runtime_checkable
class ProviderAdapter(Protocol):
    """Minimal interface implemented by a concrete provider integration."""

    def status(self) -> ProviderStatus:
        """Return current verified access and quota information."""

    def generate(self, prompt: str) -> str:
        """Generate one response; implementations must not enable paid fallback."""


class GuardedProvider:
    """Apply BotAI's free-only and per-run limits around a provider adapter.

    The adapter is responsible for obtaining truthful status from the provider.
    BotAI fails closed when free access is unverified, quota is exhausted, or
    paid fallback is enabled. Calls are counted before dispatch so exceptions
    cannot create an unbounded retry loop.
    """

    def __init__(self, adapter: ProviderAdapter, *, max_calls_per_run: int) -> None:
        if max_calls_per_run < 0:
            raise ValueError("max_calls_per_run must be non-negative")
        self.adapter = adapter
        self.max_calls_per_run = max_calls_per_run
        self.calls_used = 0

    def generate(self, prompt: str) -> str:
        if not prompt.strip():
            raise ValueError("prompt must be non-empty")
        if self.calls_used >= self.max_calls_per_run:
            raise ProviderAccessError("BotAI per-run inference budget exhausted")

        status = self.adapter.status()
        if not status.free_access_verified:
            raise ProviderAccessError("provider free access is not verified")
        if status.paid_fallback_enabled:
            raise ProviderAccessError("paid provider fallback is prohibited")
        if status.quota_remaining <= 0:
            raise ProviderAccessError("provider free quota exhausted; stopping")

        self.calls_used += 1
        response = self.adapter.generate(prompt)
        if not isinstance(response, str) or not response.strip():
            raise ProviderAccessError("provider returned an empty or invalid response")
        return response
