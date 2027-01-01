"""Opt-in, append-only JSONL storage for validated task-agent results."""

from __future__ import annotations

import json
import os
import uuid
from collections import deque
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from botai.interprocess_lock import interprocess_lock
from botai.models import TaskAgentResult
from botai.path_locks import lock_for_path

_ENVELOPE_FIELDS = {
    "schema_version",
    "record_id",
    "idempotency_key",
    "stored_at",
    "result",
}


class ResultStoreConflictError(ValueError):
    """Raised when an idempotency key is reused for different result content."""


def _reject_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant: {value}")


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _validate_timestamp(value: Any, field_name: str) -> None:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a timezone-aware ISO timestamp")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a timezone-aware ISO timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field_name} must be a timezone-aware ISO timestamp")


class TaskAgentResultStore:
    """Persist validated results only when a caller explicitly invokes append."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).resolve()
        self._lock = lock_for_path(self.path)

    @staticmethod
    def _validate_record(record: Any) -> dict[str, Any]:
        if not isinstance(record, dict) or set(record) != _ENVELOPE_FIELDS:
            raise ValueError("result record fields do not match the storage schema")
        if type(record["schema_version"]) is not int or record["schema_version"] != 1:
            raise ValueError("unsupported result record schema version")
        try:
            parsed_id = uuid.UUID(record["record_id"])
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("record_id must be a valid UUID") from exc
        if str(parsed_id) != record["record_id"]:
            raise ValueError("record_id must use canonical UUID format")
        key = record["idempotency_key"]
        if key is not None and (not isinstance(key, str) or not key.strip()):
            raise ValueError("idempotency_key must be null or a non-empty string")
        _validate_timestamp(record["stored_at"], "stored_at")
        result = TaskAgentResult.from_dict(record["result"])
        return {
            "schema_version": 1,
            "record_id": str(parsed_id),
            "idempotency_key": key,
            "stored_at": record["stored_at"],
            "result": result.to_dict(),
        }

    def list(
        self,
        task_id: str | None = None,
        role_id: str | None = None,
        step_id: str | None = None,
        limit: int | None = None,
        record_id: str | None = None,
    ) -> tuple[dict[str, Any], ...]:
        """Read validated records under process-local and OS-level locks."""
        with self._lock, interprocess_lock(self.path):
            return self._list_unlocked(
                task_id=task_id, role_id=role_id, step_id=step_id,
                limit=limit, record_id=record_id,
            )

    def _list_unlocked(
        self,
        task_id: str | None = None,
        role_id: str | None = None,
        step_id: str | None = None,
        limit: int | None = None,
        record_id: str | None = None,
    ) -> tuple[dict[str, Any], ...]:
        """Read and validate the complete history while the caller holds locks."""
        if limit is not None and (type(limit) is not int or limit < 1):
            raise ValueError("limit must be a positive integer or None")
        if not self.path.exists():
            return ()
        records: list[dict[str, Any]] | deque[dict[str, Any]]
        records = [] if limit is None else deque(maxlen=limit)
        try:
            with self.path.open("r", encoding="utf-8") as stream:
                for line_number, line in enumerate(stream, start=1):
                    try:
                        raw = json.loads(
                            line,
                            parse_constant=_reject_constant,
                            object_pairs_hook=_reject_duplicate_keys,
                        )
                        record = self._validate_record(raw)
                    except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
                        raise ValueError(
                            f"invalid task-agent result record at line {line_number}"
                        ) from exc
                    result = record["result"]
                    if (
                        (record_id is None or record["record_id"] == record_id)
                        and (task_id is None or result["task_id"] == task_id)
                        and (role_id is None or result["role_id"] == role_id)
                        and (step_id is None or result["step_id"] == step_id)
                    ):
                        records.append(record)
        except UnicodeDecodeError as exc:
            raise ValueError("result store contains invalid UTF-8") from exc
        return tuple(records)

    def list_metadata(
        self,
        task_id: str | None = None,
        role_id: str | None = None,
        step_id: str | None = None,
        limit: int | None = None,
        record_id: str | None = None,
    ) -> tuple[dict[str, Any], ...]:
        """Return safe result metadata without exposing generated response text."""
        records = self.list(
            task_id=task_id,
            role_id=role_id,
            step_id=step_id,
            limit=limit,
            record_id=record_id,
        )
        return tuple(
            {
                "record_id": record["record_id"],
                "task_id": record["result"]["task_id"],
                "role_id": record["result"]["role_id"],
                "step_id": record["result"]["step_id"],
                "generated_at": record["result"]["generated_at"],
                "stored_at": record["stored_at"],
                "idempotency_key_present": record["idempotency_key"] is not None,
            }
            for record in records
        )

    def append(
        self, result: TaskAgentResult, *, idempotency_key: str | None = None
    ) -> dict[str, Any]:
        """Append safely against concurrent writers across cooperating processes."""
        with self._lock, interprocess_lock(self.path):
            return self._append_locked(result, idempotency_key=idempotency_key)

    def _append_locked(
        self, result: TaskAgentResult, *, idempotency_key: str | None = None
    ) -> dict[str, Any]:
        """Append one validated result; identical keyed retries return the prior record."""
        if not isinstance(result, TaskAgentResult):
            raise ValueError("result must be a TaskAgentResult instance")
        if idempotency_key is not None and (
            not isinstance(idempotency_key, str) or not idempotency_key.strip()
        ):
            raise ValueError("idempotency_key must be null or a non-empty string")

        result_data = result.to_dict()
        if idempotency_key is not None:
            for existing in self._list_unlocked():
                if existing["idempotency_key"] == idempotency_key:
                    if existing["result"] != result_data:
                        raise ResultStoreConflictError(
                            "idempotency key already exists for different result content"
                        )
                    return existing

        record = {
            "schema_version": 1,
            "record_id": str(uuid.uuid4()),
            "idempotency_key": idempotency_key,
            "stored_at": datetime.now(UTC).isoformat(),
            "result": result_data,
        }
        validated = self._validate_record(record)
        encoded = json.dumps(
            validated, ensure_ascii=False, sort_keys=True, allow_nan=False
        ) + "\n"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        return validated
