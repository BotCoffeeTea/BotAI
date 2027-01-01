"""Tests for atomic read-modify-write state updates."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from botai.state import StateStore


def test_concurrent_updates_do_not_lose_changes(tmp_path) -> None:
    store = StateStore(tmp_path / "state.json")
    store.save({"count": 0})

    def increment_many(_: int) -> None:
        for _ in range(25):
            store.update(lambda state: state.update(count=state["count"] + 1))

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(increment_many, range(8)))

    assert store.load() == {"count": 200}


def test_update_returns_mutator_result_and_persists_state(tmp_path) -> None:
    store = StateStore(tmp_path / "state.json")

    result = store.update(lambda state: state.update(ready=True) or "saved")

    assert result == "saved"
    assert store.load() == {"ready": True}


def test_failed_mutator_does_not_persist_partial_changes(tmp_path) -> None:
    store = StateStore(tmp_path / "state.json")
    store.save({"value": "original"})

    def fail(state: dict[str, object]) -> None:
        state["value"] = "changed"
        raise RuntimeError("mutation failed")

    with pytest.raises(RuntimeError, match="mutation failed"):
        store.update(fail)

    assert store.load() == {"value": "original"}


def test_update_rejects_non_callable_mutator(tmp_path) -> None:
    store = StateStore(tmp_path / "state.json")

    with pytest.raises(ValueError, match="mutate must be callable"):
        store.update(None)
