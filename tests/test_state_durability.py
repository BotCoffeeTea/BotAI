"""Durability tests for atomic state replacement."""

import os

import pytest

from botai.state import StateStore


@pytest.mark.skipif(os.name != "posix", reason="directory fsync is POSIX-specific")
def test_save_fsyncs_state_file_and_parent_directory(tmp_path, monkeypatch) -> None:
    calls: list[int] = []

    def record_fsync(descriptor: int) -> None:
        calls.append(descriptor)

    monkeypatch.setattr(os, "fsync", record_fsync)
    path = tmp_path / "state.json"

    StateStore(path).save({"revision": 1})

    assert len(calls) == 2
    assert StateStore(path).load() == {"revision": 1}


@pytest.mark.skipif(os.name != "posix", reason="directory fsync is POSIX-specific")
def test_directory_fsync_failure_propagates_after_atomic_replace(
    tmp_path, monkeypatch
) -> None:
    original_fsync = os.fsync
    calls = 0

    def fail_directory_fsync(descriptor: int) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("simulated directory sync failure")
        original_fsync(descriptor)

    monkeypatch.setattr(os, "fsync", fail_directory_fsync)
    path = tmp_path / "state.json"

    with pytest.raises(OSError, match="simulated directory sync failure"):
        StateStore(path).save({"revision": 2})

    # The atomic replace already happened; the error means rename durability is uncertain.
    assert StateStore(path).load() == {"revision": 2}
    assert list(tmp_path.glob(".state.json.*.tmp")) == []
