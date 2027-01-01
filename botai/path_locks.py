"""Shared process-local locks for file-backed stores."""

from __future__ import annotations

import threading
import weakref
from pathlib import Path
from typing import Any

_LOCKS: weakref.WeakValueDictionary[Path, Any] = weakref.WeakValueDictionary()
_LOCKS_GUARD = threading.Lock()


def lock_for_path(path: str | Path) -> Any:
    """Return a shared reentrant lock for a resolved path while it is in use."""
    key = Path(path).resolve()
    with _LOCKS_GUARD:
        lock = _LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _LOCKS[key] = lock
        return lock
