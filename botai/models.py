""""Typed task and execution-plan models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class TaskStatus(StrEnum):
    QUEUED = "queued"
    PLANNED = "planned"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class TaskAgentResult:
    """Validated, reviewable output from one task-step agent inference."""

    task_id: str
    role_id: str
    step_id: str
    response: str
    generated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def __post_init__(self) -> None:
        for name in ("task_id", "role_id", "step_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if not isinstance(self.response, str) or not self.response.strip():
            raise ValueError("response must be a non-empty string")
        _validate_aware_timestamp(self.generated_at, "result generated_at")

    def to_dict(self) -> dict[str, str]:
        """Return a JSON-compatible snapshot without persisting it implicitly."""
        return {
            "task_id": self.task_id,
            "role_id": self.role_id,
            "step_id": self.step_id,
            "response": self.response,
            "generated_at": self.generated_at,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> TaskAgentResult:
        """Build a result from an exact, validated mapping."""
        expected = {"task_id", "role_id", "step_id", "response", "generated_at"}
        if not isinstance(value, dict):
            raise ValueError("task-agent result must be an object")
        if set(value) != expected:
            raise ValueError("task-agent result fields do not match the schema")
        return cls(**value)


@dataclass(frozen=True, slots=True)
class Task:
    id: str
    title: str
    description: str = ""
    status: TaskStatus = TaskStatus.QUEUED
    agent_ids: tuple[str, ...] = ()
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("task id must be a non-empty string")
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError("task title must be a non-empty string")
        if not isinstance(self.description, str):
            raise ValueError("task description must be a string")
        if not isinstance(self.status, TaskStatus):
            raise ValueError("task status must be a TaskStatus")
        if not isinstance(self.agent_ids, tuple) or any(
            not isinstance(item, str) or not item.strip() for item in self.agent_ids
        ):
            raise ValueError("agent_ids must be a tuple of non-empty strings")
        if len(set(self.agent_ids)) != len(self.agent_ids):
            raise ValueError("agent_ids must be unique")
        _validate_aware_timestamp(self.created_at, "task created_at")


@dataclass(frozen=True, slots=True)
class PlanStep:
    id: str
    description: str
    depends_on: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("step id must be a non-empty string")
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("step description must be a non-empty string")
        if not isinstance(self.depends_on, tuple) or any(
            not isinstance(item, str) or not item.strip() for item in self.depends_on
        ):
            raise ValueError("step dependencies must be a tuple of non-empty strings")
        if len(set(self.depends_on)) != len(self.depends_on):
            raise ValueError("step dependencies must be unique")
        if self.id in self.depends_on:
            raise ValueError("a step cannot depend on itself")


@dataclass(frozen=True, slots=True)
class ExecutionPlan:
    task_id: str
    steps: tuple[PlanStep, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.task_id, str) or not self.task_id.strip():
            raise ValueError("task_id must be a non-empty string")
        if not isinstance(self.steps, tuple) or any(
            not isinstance(step, PlanStep) for step in self.steps
        ):
            raise ValueError("plan steps must be a tuple of PlanStep objects")
        validate_plan(self.steps)


def _validate_aware_timestamp(value: str, field_name: str) -> None:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a timezone-aware ISO timestamp")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a timezone-aware ISO timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field_name} must be a timezone-aware ISO timestamp")


def validate_plan(steps: tuple[PlanStep, ...]) -> None:
    """Reject malformed step collections, duplicate IDs, missing dependencies, and cycles."""
    if not isinstance(steps, tuple) or any(not isinstance(step, PlanStep) for step in steps):
        raise ValueError("plan steps must be a tuple of PlanStep objects")

    by_id = {step.id: step for step in steps}
    if len(by_id) != len(steps):
        raise ValueError("plan step IDs must be unique")
    for step in steps:
        missing = set(step.depends_on) - by_id.keys()
        if missing:
            raise ValueError(f"step {step.id} has unknown dependencies: {sorted(missing)}")

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(step_id: str) -> None:
        if step_id in visiting:
            raise ValueError("execution plan contains a dependency cycle")
        if step_id in visited:
            return
        visiting.add(step_id)
        for dependency in by_id[step_id].depends_on:
            visit(dependency)
        visiting.remove(step_id)
        visited.add(step_id)

    for step_id in by_id:
        visit(step_id)
