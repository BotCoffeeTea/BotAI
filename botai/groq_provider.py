"""Optional Groq chat-completions adapter with fail-closed free-tier controls.

This adapter is inert until explicitly constructed by an application. The
free-tier confirmation is an operator attestation based on the account
console; Groq's API does not expose a documented preflight free-plan check.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from threading import RLock
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from botai.provider import ProviderAccessError, ProviderStatus

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"


class GroqFreeAdapter:
    """Call Groq only under an explicit free-tier attestation and local cap.

    The per-instance request budget is deliberately conservative and is not a
    replacement for the account's provider-side limits. A 429 response opens a
    circuit for the lifetime of this adapter instance; no retry or model switch
    is attempted.
    """

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        free_access_confirmed: bool,
        max_requests: int = 10,
        max_output_tokens: int = 512,
        max_prompt_chars: int = 12_000,
        max_response_bytes: int = 1_000_000,
        timeout_seconds: float = 20.0,
        opener: Callable[..., Any] = urlopen,
    ) -> None:
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("Groq API key is required")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Groq model ID is required")
        if type(free_access_confirmed) is not bool:
            raise ValueError("free_access_confirmed must be a boolean")
        if type(max_requests) is not int or max_requests < 1:
            raise ValueError("max_requests must be a positive integer")
        if type(max_output_tokens) is not int or max_output_tokens < 1:
            raise ValueError("max_output_tokens must be a positive integer")
        if type(max_prompt_chars) is not int or max_prompt_chars < 1:
            raise ValueError("max_prompt_chars must be a positive integer")
        if type(max_response_bytes) is not int or max_response_bytes < 1:
            raise ValueError("max_response_bytes must be a positive integer")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
            raise ValueError("timeout_seconds must be a positive number")
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be a finite positive number")
        if not callable(opener):
            raise ValueError("opener must be callable")

        self._api_key = api_key
        self.model = model
        self._free_access_confirmed = free_access_confirmed
        self.max_requests = max_requests
        self.max_output_tokens = max_output_tokens
        self.max_prompt_chars = max_prompt_chars
        self.max_response_bytes = max_response_bytes
        self.timeout_seconds = float(timeout_seconds)
        self._opener = opener
        self._requests_used = 0
        self._remote_remaining_requests: int | None = None
        self._rate_limited = False
        self._lock = RLock()

    def status(self) -> ProviderStatus:
        with self._lock:
            local_remaining = max(0, self.max_requests - self._requests_used)
            remaining = local_remaining
            if self._remote_remaining_requests is not None:
                remaining = min(remaining, self._remote_remaining_requests)
            if self._rate_limited:
                remaining = 0
            return ProviderStatus(
                provider_id="groq",
                free_access_verified=self._free_access_confirmed,
                quota_remaining=remaining,
                paid_fallback_enabled=False,
            )

    def generate(self, prompt: str) -> str:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must be a non-empty string")
        if len(prompt) > self.max_prompt_chars:
            raise ValueError(
                f"prompt exceeds local limit of {self.max_prompt_chars} characters"
            )
        with self._lock:
            return self._generate_locked(prompt)

    def _generate_locked(self, prompt: str) -> str:
        current = self.status()
        if not current.free_access_verified:
            raise ProviderAccessError(
                "Groq Free access has not been explicitly confirmed by the account owner"
            )
        if current.quota_remaining <= 0:
            raise ProviderAccessError("Groq local/provider quota exhausted; stopping")

        payload = json.dumps(
            {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": self.max_output_tokens,
                "temperature": 0,
            }
        ).encode("utf-8")
        request = Request(
            GROQ_CHAT_COMPLETIONS_URL,
            data=payload,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        # Count before dispatch: failed requests cannot trigger hidden retries.
        self._requests_used += 1
        try:
            with self._opener(request, timeout=self.timeout_seconds) as response:
                remaining_header = response.headers.get("x-ratelimit-remaining-requests")
                if remaining_header is not None:
                    try:
                        self._remote_remaining_requests = max(0, int(remaining_header))
                    except (TypeError, ValueError):
                        self._remote_remaining_requests = 0
                raw_body = response.read(self.max_response_bytes + 1)
                if not isinstance(raw_body, bytes):
                    raise ProviderAccessError("Groq returned an invalid response body")
                if len(raw_body) > self.max_response_bytes:
                    raise ProviderAccessError("Groq response exceeded the local size limit")
        except HTTPError as exc:
            # HTTPError is also a response stream; release it on every HTTP failure.
            try:
                exc.close()
            except OSError:
                pass
            if exc.code == 429:
                self._rate_limited = True
                raise ProviderAccessError(
                    "Groq returned HTTP 429; adapter stopped without retry"
                ) from None
            if exc.code in {401, 403}:
                raise ProviderAccessError(
                    f"Groq rejected authentication/authorization (HTTP {exc.code})"
                ) from None
            raise ProviderAccessError(
                f"Groq request failed (HTTP {exc.code}); no retry attempted"
            ) from None
        except (URLError, TimeoutError, OSError):
            raise ProviderAccessError(
                "Groq network request failed; no retry attempted"
            ) from None

        try:
            result = json.loads(raw_body)
            content = result["choices"][0]["message"]["content"]
        except (json.JSONDecodeError, KeyError, IndexError, TypeError):
            raise ProviderAccessError("Groq returned an invalid response payload") from None
        if not isinstance(content, str) or not content.strip():
            raise ProviderAccessError("Groq returned an empty response")
        return content
