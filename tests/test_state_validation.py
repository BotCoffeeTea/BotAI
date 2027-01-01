"""Regression tests for malformed and invalid state-store data."""

import os

import pytest

from botai.state import StateStore


def test_state_store_rejects_malformed_json_with_clear_error(tmp_path) -> None:
    path = tmp_path / "state.json"
    path.write_text("{broken", encoding="utf-8")

    with pytest.raises(ValueError, match="not valid UTF-8 JSON"):
        StateStore(path).load()


def test_state_store_rejects_invalid_utf8(tmp_path) -> None:
    path = tmp_path / "state.json"
    path.write_bytes(bytes([255, 254]))

    with pytest.raises(ValueError, match="not valid UTF-8 JSON"):
        StateStore(path).load()


@pytest.mark.parametrize("invalid_state", [None, [], "invalid", 7])
def test_state_store_rejects_non_object_on_save(tmp_path, invalid_state) -> None:
    path = tmp_path / "state.json"

    with pytest.raises(ValueError, match="state must be a JSON object"):
        StateStore(path).save(invalid_state)

    assert not path.exists()


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_state_store_rejects_nonstandard_json_constants(tmp_path, constant) -> None:
    path = tmp_path / "state.json"
    path.write_text('{"value": ' + constant + "}", encoding="utf-8")

    with pytest.raises(ValueError, match="not valid UTF-8 JSON"):
        StateStore(path).load()


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_state_store_rejects_non_finite_numbers_on_save(tmp_path, value) -> None:
    path = tmp_path / "state.json"

    with pytest.raises(ValueError):
        StateStore(path).save({"value": value})

    assert not path.exists()


@pytest.mark.parametrize(
    "raw_state",
    [
        '{"task": 1, "task": 2}',
        '{"tasks": {"task-1": {"status": "queued", "status": "failed"}}}',
    ],
)
def test_state_store_rejects_duplicate_json_keys(tmp_path, raw_state: str) -> None:
    path = tmp_path / "state.json"
    path.write_text(raw_state, encoding="utf-8")

    with pytest.raises(ValueError, match="not valid UTF-8 JSON"):
        StateStore(path).load()


def test_failed_serialization_preserves_existing_state_and_cleans_temp_file(tmp_path) -> None:
    path = tmp_path / "state.json"
    store = StateStore(path)
    store.save({"revision": 1})

    with pytest.raises(TypeError):
        store.save({"revision": 2, "unsupported": object()})

    assert store.load() == {"revision": 1}
    assert list(tmp_path.glob(".state.json.*.tmp")) == []


def test_failed_atomic_replace_preserves_existing_state_and_cleans_temp_file(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "state.json"
    store = StateStore(path)
    store.save({"revision": 1})

    def fail_replace(source, destination) -> None:
        raise OSError("simulated atomic replace failure")

    monkeypatch.setattr("botai.state.os.replace", fail_replace)

    with pytest.raises(OSError, match="simulated atomic replace failure"):
        store.save({"revision": 2})

    assert store.load() == {"revision": 1}
    assert list(tmp_path.glob(".state.json.*.tmp")) == []


def test_directory_fsync_failure_reports_error_after_atomic_replace(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "state.json"
    store = StateStore(path)
    store.save({"revision": 1})

    def fail_directory_fsync(directory) -> None:
        raise OSError("simulated directory fsync failure")

    monkeypatch.setattr("botai.state._fsync_directory", fail_directory_fsync)

    with pytest.raises(OSError, match="simulated directory fsync failure"):
        store.save({"revision": 2})

    # os.replace already committed the new file; only directory-entry
    # durability confirmation failed.
    assert store.load() == {"revision": 2}
    assert list(tmp_path.glob(".state.json.*.tmp")) == []


def test_fdopen_failure_closes_raw_descriptor_and_cleans_temp_file(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "state.json"
    store = StateStore(path)
    descriptors: list[int] = []

    def fail_fdopen(descriptor: int, *args, **kwargs):
        descriptors.append(descriptor)
        raise OSError("simulated fdopen failure")

    monkeypatch.setattr("botai.state.os.fdopen", fail_fdopen)

    with pytest.raises(OSError, match="simulated fdopen failure"):
        store.save({"revision": 1})

    assert len(descriptors) == 1
    with pytest.raises(OSError):
        os.fstat(descriptors[0])
    assert not path.exists()
    assert list(tmp_path.glob(".state.json.*.tmp")) == []
