"""Append-only, local JSONL memory for auditable orchestration events."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class PersistentMemory:
    """Store structured events locally; callers must exclude secrets and personal data."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def append(self, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not event_type.strip():
            raise ValueError("event_type must be non-empty")
        record = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event_type": event_type,
            "payload": payload,
        }
        encoded = json.dumps(record, ensure_ascii=False, sort_keys=True)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(encoded + "\n")
        return record

    def read_all(self) -> tuple[dict[str, Any], ...]:
        if not self.path.exists():
            return ()
        records: list[dict[str, Any]] = []
        with self.path.open(encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, start=1):
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"invalid memory record at line {line_number}") from exc
                if not isinstance(record, dict) or not {
                    "timestamp", "event_type", "payload"
                }.issubset(record):
                    raise ValueError(f"invalid memory record at line {line_number}")
                if not isinstance(record["event_type"], str) or not isinstance(
                    record["payload"], dict
                ):
                    raise ValueError(f"invalid memory record at line {line_number}")
                records.append(record)
        return tuple(records)
