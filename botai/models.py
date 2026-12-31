"""Typed task and execution-plan models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class TaskStatus(StrEnum):
    QUEUED = "queued"
    PLANNED = "planned"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class Task:
    id: str
    title: str
    description: str = ""
    status: TaskStatus = TaskStatus.QUEUED
    agent_ids: tuple[str, ...] = ()
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.title.strip():
            raise ValueError("task id and title must be non-empty")
        if len(set(self.agent_ids)) != len(self.agent_ids):
            raise ValueError("agent_ids must be unique")


@dataclass(frozen=True, slots=True)
class PlanStep:
    id: str
    description: str
    depends_on: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.description.strip():
            raise ValueError("step id and description must be non-empty")
        if self.id in self.depends_on:
            raise ValueError("a step cannot depend on itself")


@dataclass(frozen=True, slots=True)
class ExecutionPlan:
    task_id: str
    steps: tuple[PlanStep, ...]

    def __post_init__(self) -> None:
        if not self.task_id.strip():
            raise ValueError("task_id must be non-empty")
        validate_plan(self.steps)


def validate_plan(steps: tuple[PlanStep, ...]) -> None:
    """Reject duplicate IDs, missing dependencies, and dependency cycles."""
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
