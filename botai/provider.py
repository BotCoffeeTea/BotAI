"""Fail-closed provider contracts and free-quota guarded inference."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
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
        if not isinstance(self.provider_id, str) or not self.provider_id.strip():
            raise ValueError("provider_id must be non-empty")
        if type(self.free_access_verified) is not bool:
            raise ValueError("free_access_verified must be a boolean")
        if type(self.paid_fallback_enabled) is not bool:
            raise ValueError("paid_fallback_enabled must be a boolean")
        if type(self.quota_remaining) is not int or self.quota_remaining < 0:
            raise ValueError("quota_remaining must be a non-negative integer")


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
    Access checks and dispatch are serialized to avoid concurrent calls racing
    against a stale quota response. Calls are counted before dispatch so errors
    cannot create an unbounded retry loop.
    """

    def __init__(self, adapter: ProviderAdapter, *, max_calls_per_run: int) -> None:
        if type(max_calls_per_run) is not int or max_calls_per_run < 0:
            raise ValueError("max_calls_per_run must be a non-negative integer")
        self.adapter = adapter
        self.max_calls_per_run = max_calls_per_run
        self.calls_used = 0
        self._lock = Lock()

    def generate(self, prompt: str) -> str:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must be a non-empty string")

        with self._lock:
            if self.calls_used >= self.max_calls_per_run:
                raise ProviderAccessError("BotAI per-run inference budget exhausted")

            status = self.adapter.status()
            if not isinstance(status, ProviderStatus):
                raise ProviderAccessError("provider returned invalid access status")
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
