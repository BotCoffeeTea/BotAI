"""Append-only, local JSONL memory for auditable orchestration events."""

from __future__ import annotations

import json
import threading
import weakref
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _reject_nonstandard_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant: {value}")


def _validate_string_object_keys(value: Any, seen: set[int] | None = None) -> None:
    """Reject non-string keys before JSON encoding can coerce them."""
    if seen is None:
        seen = set()
    if isinstance(value, (dict, list, tuple)):
        identity = id(value)
        if identity in seen:
            return
        seen.add(identity)
    if isinstance(value, dict):
        for key, nested in value.items():
            if not isinstance(key, str):
                raise ValueError("memory payload object keys must be strings")
            _validate_string_object_keys(nested, seen)
    elif isinstance(value, (list, tuple)):
        for nested in value:
            _validate_string_object_keys(nested, seen)


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject ambiguous JSON objects containing repeated keys."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


_PATH_LOCKS: weakref.WeakValueDictionary[Path, Any] = weakref.WeakValueDictionary()
_PATH_LOCKS_GUARD = threading.Lock()


def _lock_for_path(path: Path) -> Any:
    key = path.resolve()
    with _PATH_LOCKS_GUARD:
        lock = _PATH_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _PATH_LOCKS[key] = lock
        return lock


class PersistentMemory:
    """Store structured events locally; callers must exclude secrets and personal data."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._lock = _lock_for_path(self.path)

    def append(self, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(event_type, str) or not event_type.strip():
            raise ValueError("event_type must be a non-empty string")
        if not isinstance(payload, dict):
            raise ValueError("payload must be an object")
        _validate_string_object_keys(payload)
        record = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event_type": event_type,
            "payload": payload,
        }
        try:
            encoded = json.dumps(
                record, ensure_ascii=False, sort_keys=True, allow_nan=False
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("memory payload must contain valid JSON values") from exc
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            with self.path.open("a", encoding="utf-8") as stream:
                stream.write(encoded + "\n")
                stream.flush()
        return record

    def read_all(self) -> tuple[dict[str, Any], ...]:
        with self._lock:
            if not self.path.exists():
                return ()
            records: list[dict[str, Any]] = []
            try:
                with self.path.open(encoding="utf-8") as stream:
                    for line_number, line in enumerate(stream, start=1):
                        try:
                            record = json.loads(
                                line,
                                parse_constant=_reject_nonstandard_constant,
                                object_pairs_hook=_reject_duplicate_keys,
                            )
                        except (json.JSONDecodeError, ValueError) as exc:
                            raise ValueError(
                                f"invalid memory record at line {line_number}"
                            ) from exc
                        if not isinstance(record, dict) or not {
                            "timestamp", "event_type", "payload"
                        }.issubset(record):
                            raise ValueError(
                                f"invalid memory record at line {line_number}"
                            )
                        timestamp = record["timestamp"]
                        event_type = record["event_type"]
                        payload = record["payload"]
                        if not isinstance(timestamp, str):
                            raise ValueError(
                                f"invalid memory timestamp at line {line_number}"
                            )
                        try:
                            parsed_timestamp = datetime.fromisoformat(timestamp)
                        except ValueError as exc:
                            raise ValueError(
                                f"invalid memory timestamp at line {line_number}"
                            ) from exc
                        if (
                            parsed_timestamp.tzinfo is None
                            or parsed_timestamp.utcoffset() is None
                        ):
                            raise ValueError(
                                f"invalid memory timestamp at line {line_number}: timezone required"
                            )
                        if not isinstance(event_type, str) or not event_type.strip():
                            raise ValueError(
                                f"invalid memory event_type at line {line_number}"
                            )
                        if not isinstance(payload, dict):
                            raise ValueError(
                                f"invalid memory payload at line {line_number}"
                            )
                        records.append(record)
            except UnicodeDecodeError as exc:
                raise ValueError("memory file contains invalid UTF-8") from exc
            return tuple(records)
