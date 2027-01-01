"""Tests for shared process-local file path locks."""

import gc
import weakref

from botai.path_locks import lock_for_path


def test_same_resolved_path_shares_reentrant_lock(tmp_path) -> None:
    path = tmp_path / "state.jsonl"

    first = lock_for_path(path)
    second = lock_for_path(path.parent / "." / path.name)

    assert first is second
    with first:
        with second:
            pass


def test_unused_path_lock_is_reclaimed(tmp_path) -> None:
    lock = lock_for_path(tmp_path / "temporary.jsonl")
    lock_ref = weakref.ref(lock)

    del lock
    gc.collect()

    assert lock_ref() is None
