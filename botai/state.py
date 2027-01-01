""""Crash-safe JSON state persistence for small orchestration records."""

from __future__ import annotations

import json
import os
import re
import stat
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

from botai.interprocess_lock import interprocess_lock
from botai.path_locks import lock_for_path

T = TypeVar("T")


def _reject_nonstandard_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant: {value}")


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject ambiguous JSON objects containing repeated keys."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _fsync_directory(directory: Path) -> None:
    """Persist directory-entry changes after an atomic replace on POSIX."""
    if os.name != "posix":
        return
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    descriptor = os.open(directory, flags)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


class StateStore:
    """Persist a JSON object with thread- and process-safe updates."""

    def __init__(self, path: str | Path) -> None:
        # Atomic replacement must target the resolved file, not replace a symlink.
        self.path = Path(path).resolve()

    def _load_unlocked(self) -> dict[str, Any]:
        if not self.path.exists():
            return {}
        try:
            with self.path.open(encoding="utf-8") as stream:
                value = json.load(
                    stream,
                    parse_constant=_reject_nonstandard_constant,
                    object_pairs_hook=_reject_duplicate_keys,
                )
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            raise ValueError(f"state file is not valid UTF-8 JSON: {self.path}") from exc
        if not isinstance(value, dict):
            raise ValueError("state file must contain a JSON object")
        return value

    def load(self) -> dict[str, Any]:
        with lock_for_path(self.path):
            with interprocess_lock(self.path):
                return self._load_unlocked()

    def _remove_orphaned_temporary_files(self) -> None:
        """Remove abandoned temp files for this state path while its lock is held."""
        prefix = f".{self.path.name}."
        with os.scandir(self.path.parent) as entries:
            for entry in entries:
                if re.fullmatch(re.escape(prefix) + r"[^./\\\\]+\\.tmp", entry.name) is None:
                    continue
                try:
                    if stat.S_ISREG(entry.stat(follow_symlinks=False).st_mode):
                        os.unlink(entry.path)
                except FileNotFoundError:
                    # A non-cooperating process may have removed the entry.
                    continue

    def _save_unlocked(self, state: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # save() and update() hold the per-path inter-process lock here, so
        # no cooperating writer can still own a matching temporary file.
        self._remove_orphaned_temporary_files()
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{self.path.name}.", suffix=".tmp", dir=self.path.parent
        )
        try:
            stream = os.fdopen(descriptor, "w", encoding="utf-8")
            descriptor = -1  # The stream now owns the file descriptor.
            with stream:
                json.dump(
                    state,
                    stream,
                    ensure_ascii=False,
                    indent=2,
                    sort_keys=True,
                    allow_nan=False,
                )
                stream.write("\\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_name, self.path)
            _fsync_directory(self.path.parent)
        except BaseException:
            if descriptor >= 0:
                os.close(descriptor)
            Path(temporary_name).unlink(missing_ok=True)
            raise

    def save(self, state: dict[str, Any]) -> None:
        if not isinstance(state, dict):
            raise ValueError("state must be a JSON object")
        with lock_for_path(self.path):
            with interprocess_lock(self.path):
                self._save_unlocked(state)

    def update(self, mutate: Callable[[dict[str, Any]], T]) -> T:
        """Atomically load, mutate, and persist state across threads and processes."""
        if not callable(mutate):
            raise ValueError("mutate must be callable")
        with lock_for_path(self.path):
            with interprocess_lock(self.path):
                state = self._load_unlocked()
                result = mutate(state)
                self._save_unlocked(state)
                return result
