"""Platform-specific tests for cross-process advisory locks."""

import errno
import os
import sys
from types import SimpleNamespace

import pytest

from botai import interprocess_lock as lock_module


def test_windows_locking_propagates_non_contention_errors(tmp_path, monkeypatch) -> None:
    def fail_locking(*_args) -> None:
        raise OSError(errno.EINVAL, "invalid lock operation")

    fake_msvcrt = SimpleNamespace(
        LK_NBLCK=1,
        LK_UNLCK=2,
        locking=fail_locking,
    )
    monkeypatch.setitem(sys.modules, "msvcrt", fake_msvcrt)
    monkeypatch.setattr(
        lock_module,
        "os",
        SimpleNamespace(name="nt", SEEK_END=os.SEEK_END),
    )

    with pytest.raises(OSError, match="invalid lock operation"):
        with lock_module.interprocess_lock(tmp_path / "state.json"):
            pytest.fail("lock acquisition should have failed")


def test_windows_locking_retries_contention_and_unlocks_after_error(
    tmp_path, monkeypatch
) -> None:
    calls: list[int] = []
    sleeps: list[float] = []

    def locking(_descriptor: int, operation: int, _length: int) -> None:
        calls.append(operation)
        if operation == 1 and calls.count(1) == 1:
            raise OSError(errno.EACCES, "lock is held")

    fake_msvcrt = SimpleNamespace(LK_NBLCK=1, LK_UNLCK=2, locking=locking)
    monkeypatch.setitem(sys.modules, "msvcrt", fake_msvcrt)
    monkeypatch.setattr(
        lock_module,
        "os",
        SimpleNamespace(name="nt", SEEK_END=os.SEEK_END),
    )
    monkeypatch.setattr(lock_module.time, "sleep", sleeps.append)

    with pytest.raises(RuntimeError, match="body failed"):
        with lock_module.interprocess_lock(tmp_path / "state.json"):
            raise RuntimeError("body failed")

    assert calls == [fake_msvcrt.LK_NBLCK, fake_msvcrt.LK_NBLCK, fake_msvcrt.LK_UNLCK]
    assert sleeps == [0.05]
