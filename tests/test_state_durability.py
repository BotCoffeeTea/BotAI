"""Durability tests for atomic state replacement."""

import multiprocessing
import os

import pytest

from botai.state import StateStore


def _stop_before_state_replace(path: str, reached_replace: object) -> None:
    import botai.state as state_module

    def wait_at_replace(_source: str, _destination: str) -> None:
        reached_replace.set()
        multiprocessing.Event().wait()

    state_module.os.replace = wait_at_replace
    StateStore(path).save({"revision": 2})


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


def test_process_crash_before_replace_preserves_state_and_releases_lock(tmp_path) -> None:
    path = tmp_path / "state.json"
    store = StateStore(path)
    store.save({"revision": 1})

    context = multiprocessing.get_context("spawn")
    reached_replace = context.Event()
    worker = context.Process(
        target=_stop_before_state_replace,
        args=(str(path), reached_replace),
    )
    worker.start()
    try:
        assert reached_replace.wait(timeout=15), "worker did not reach atomic replace"
        worker.terminate()
        worker.join(timeout=10)
        assert not worker.is_alive()
        assert worker.exitcode is not None and worker.exitcode != 0

        # The previous committed file survives, and the OS releases the lock
        # when its owning process exits, so a new writer can proceed.
        assert store.load() == {"revision": 1}
        abandoned = list(tmp_path.glob(".state.json.*.tmp"))
        assert len(abandoned) == 1

        store.save({"revision": 3})
        assert store.load() == {"revision": 3}
        assert list(tmp_path.glob(".state.json.*.tmp")) == []
    finally:
        if worker.is_alive():
            worker.kill()
            worker.join(timeout=5)


def test_cleanup_does_not_remove_temp_files_for_similarly_named_state(
    tmp_path,
) -> None:
    path = tmp_path / "state.json"
    similarly_named_temp = tmp_path / ".state.json.backup.random.tmp"
    similarly_named_temp.write_text("keep", encoding="utf-8")

    StateStore(path).save({"revision": 1})

    assert similarly_named_temp.read_text(encoding="utf-8") == "keep"
    assert StateStore(path).load() == {"revision": 1}
