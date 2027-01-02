"""Tests for the opt-in Groq adapter without network access."""

import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from threading import Lock
from urllib.error import HTTPError

import pytest

from botai.groq_provider import GROQ_CHAT_COMPLETIONS_URL, GroqFreeAdapter
from botai.provider import ProviderAccessError


class FakeResponse:
    def __init__(self, body: dict, headers: dict | None = None) -> None:
        self._body = json.dumps(body).encode()
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, size: int = -1) -> bytes:
        return self._body if size < 0 else self._body[:size]


def completion(text: str = "hello") -> dict:
    return {"choices": [{"message": {"content": text}}]}


def make_adapter(opener, **overrides) -> GroqFreeAdapter:
    options = {
        "api_key": "test-secret",
        "model": "test-model",
        "free_access_confirmed": True,
        "max_requests": 2,
        "max_output_tokens": 128,
        "opener": opener,
    }
    options.update(overrides)
    return GroqFreeAdapter(**options)


def test_groq_adapter_sends_expected_request_and_parses_response() -> None:
    captured = {}

    def opener(request, *, timeout):
        captured["url"] = request.full_url
        captured["authorization"] = request.get_header("Authorization")
        captured["payload"] = json.loads(request.data)
        captured["timeout"] = timeout
        return FakeResponse(completion("generated"), {"x-ratelimit-remaining-requests": "8"})

    adapter = make_adapter(opener)
    assert adapter.generate("write a test") == "generated"
    assert captured["url"] == GROQ_CHAT_COMPLETIONS_URL
    assert captured["authorization"] == "Bearer test-secret"
    assert captured["payload"]["model"] == "test-model"
    assert captured["payload"]["max_tokens"] == 128
    assert captured["payload"]["messages"] == [
        {"role": "user", "content": "write a test"}
    ]
    assert captured["timeout"] == 20.0
    assert adapter.status().quota_remaining == 1


def test_groq_adapter_requires_explicit_free_attestation() -> None:
    called = False

    def opener(*_args, **_kwargs):
        nonlocal called
        called = True
        return FakeResponse(completion())

    adapter = make_adapter(opener, free_access_confirmed=False)
    with pytest.raises(ProviderAccessError, match="not been explicitly confirmed"):
        adapter.generate("hello")
    assert called is False


def test_groq_adapter_enforces_local_request_cap() -> None:
    calls = 0

    def opener(*_args, **_kwargs):
        nonlocal calls
        calls += 1
        return FakeResponse(completion())

    adapter = make_adapter(opener, max_requests=1)
    assert adapter.generate("first") == "hello"
    with pytest.raises(ProviderAccessError, match="quota exhausted"):
        adapter.generate("second")
    assert calls == 1


def test_groq_adapter_stops_after_http_429_without_retry() -> None:
    calls = 0

    def opener(*_args, **_kwargs):
        nonlocal calls
        calls += 1
        raise HTTPError(
            GROQ_CHAT_COMPLETIONS_URL, 429, "rate limited", {}, None
        )

    adapter = make_adapter(opener)
    with pytest.raises(ProviderAccessError, match="without retry"):
        adapter.generate("hello")
    with pytest.raises(ProviderAccessError, match="quota exhausted"):
        adapter.generate("again")
    assert calls == 1


@pytest.mark.parametrize("code", [401, 403, 500])
def test_groq_adapter_sanitizes_http_errors(code: int) -> None:
    def opener(*_args, **_kwargs):
        raise HTTPError(GROQ_CHAT_COMPLETIONS_URL, code, "private response", {}, None)

    adapter = make_adapter(opener)
    with pytest.raises(ProviderAccessError) as error:
        adapter.generate("hello")
    assert "private response" not in str(error.value)
    assert "test-secret" not in str(error.value)


def test_groq_adapter_rejects_invalid_and_empty_responses() -> None:
    adapter = make_adapter(lambda *_args, **_kwargs: FakeResponse({"invalid": True}))
    with pytest.raises(ProviderAccessError, match="invalid response"):
        adapter.generate("hello")

    empty = make_adapter(
        lambda *_args, **_kwargs: FakeResponse(completion("  "))
    )
    with pytest.raises(ProviderAccessError, match="empty response"):
        empty.generate("hello")


def test_groq_adapter_validates_configuration() -> None:
    with pytest.raises(ValueError, match="API key"):
        make_adapter(lambda *_args, **_kwargs: FakeResponse(completion()), api_key="")
    with pytest.raises(ValueError, match="positive integer"):
        make_adapter(lambda *_args, **_kwargs: FakeResponse(completion()), max_requests=0)


def test_groq_adapter_rejects_empty_prompt_without_dispatch() -> None:
    called = False

    def opener(*_args, **_kwargs):
        nonlocal called
        called = True
        return FakeResponse(completion())

    adapter = make_adapter(opener)
    with pytest.raises(ValueError, match="prompt"):
        adapter.generate(" ")
    assert called is False


def test_groq_adapter_rejects_oversized_prompt_without_dispatch() -> None:
    called = False

    def opener(*_args, **_kwargs):
        nonlocal called
        called = True
        return FakeResponse(completion())

    adapter = make_adapter(opener, max_prompt_chars=4)
    with pytest.raises(ValueError, match="exceeds local limit"):
        adapter.generate("12345")
    assert called is False


def test_groq_adapter_serializes_concurrent_request_budget() -> None:
    calls = 0
    calls_lock = Lock()

    def opener(*_args, **_kwargs):
        nonlocal calls
        with calls_lock:
            calls += 1
        return FakeResponse(completion())

    adapter = make_adapter(opener, max_requests=2)

    def dispatch(_index):
        try:
            return adapter.generate("hello")
        except ProviderAccessError:
            return "blocked"

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(dispatch, range(8)))

    assert results.count("hello") == 2
    assert results.count("blocked") == 6
    assert calls == 2
    assert adapter.status().quota_remaining == 0


def test_groq_adapter_rejects_oversized_response_body() -> None:
    body = completion("x" * 100)
    adapter = make_adapter(
        lambda *_args, **_kwargs: FakeResponse(body), max_response_bytes=32
    )
    with pytest.raises(ProviderAccessError, match="response exceeded"):
        adapter.generate("hello")


def test_groq_adapter_validates_response_size_limit() -> None:
    with pytest.raises(ValueError, match="max_response_bytes"):
        make_adapter(
            lambda *_args, **_kwargs: FakeResponse(completion()),
            max_response_bytes=0,
        )

@pytest.mark.parametrize("timeout", [0, float("nan"), float("inf"), float("-inf"), True])
def test_groq_adapter_rejects_non_finite_or_non_positive_timeout(timeout) -> None:
    with pytest.raises(ValueError, match="timeout_seconds"):
        make_adapter(
            lambda *_args, **_kwargs: FakeResponse(completion()),
            timeout_seconds=timeout,
        )


def test_groq_adapter_rejects_non_callable_opener() -> None:
    with pytest.raises(ValueError, match="opener must be callable"):
        make_adapter(None)


def test_groq_adapter_closes_http_error_response() -> None:
    response_body = BytesIO(b"private response")

    def opener(*_args, **_kwargs):
        raise HTTPError(
            GROQ_CHAT_COMPLETIONS_URL, 500, "server error", {}, response_body
        )

    adapter = make_adapter(opener)
    with pytest.raises(ProviderAccessError, match="HTTP 500"):
        adapter.generate("hello")
    assert response_body.closed
