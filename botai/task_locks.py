"""Shared process-local locks for individual task executions."""

from __future__ import annotations

import threading
import weakref
from pathlib import Path

_LOCKS: weakref.WeakValueDictionary[tuple[Path, str], threading.RLock] = (
    weakref.WeakValueDictionary()
)
_LOCKS_GUARD = threading.Lock()


def lock_for_task(path: str | Path, task_id: str) -> threading.RLock:
    """Return a shared reentrant lock for one task in one resolved state file."""
    if not isinstance(task_id, str) or not task_id.strip():
        raise ValueError("task_id must be a non-empty string")
    key = (Path(path).resolve(), task_id)
    with _LOCKS_GUARD:
        lock = _LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _LOCKS[key] = lock
        return lock
