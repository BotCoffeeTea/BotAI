"""Phase 1 orchestration facade."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from botai.models import ExecutionPlan, Task
from botai.registry import AgentRegistry
from botai.state import StateStore


class Orchestrator:
    """Coordinates validated plans and durable task state; no model calls yet."""

    def __init__(self, registry: AgentRegistry, state: StateStore) -> None:
        self.registry = registry
        self.state = state

    def enqueue(self, task: Task, plan: ExecutionPlan) -> None:
        if task.id != plan.task_id:
            raise ValueError("task and plan IDs must match")
        for role_id in task.agent_ids:
            self.registry.get(role_id)
        data: dict[str, Any] = self.state.load()
        tasks = data.setdefault("tasks", {})
        if task.id in tasks:
            raise ValueError(f"task already exists: {task.id}")
        tasks[task.id] = {
            "task": {**asdict(task), "status": task.status.value},
            "plan": {
                "task_id": plan.task_id,
                "steps": [asdict(step) for step in plan.steps],
            },
        }
        self.state.save(data)

    def get_task_record(self, task_id: str) -> dict[str, Any]:
        record = self.state.load().get("tasks", {}).get(task_id)
        if record is None:
            raise KeyError(f"unknown task: {task_id}")
        return record
