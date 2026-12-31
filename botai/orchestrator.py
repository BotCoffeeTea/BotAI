"""Orchestration facade for validated plans, state, and guarded inference."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from botai.models import ExecutionPlan, Task
from botai.provider import GuardedProvider, ProviderAccessError
from botai.registry import AgentRegistry
from botai.state import StateStore


class Orchestrator:
    """Coordinates plans and state; inference is optional and fail-closed."""

    def __init__(
        self,
        registry: AgentRegistry,
        state: StateStore,
        provider: GuardedProvider | None = None,
    ) -> None:
        self.registry = registry
        self.state = state
        self.provider = provider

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

    def run_inference(self, prompt: str) -> str:
        """Dispatch one model request only through the free-only provider guard."""
        if self.provider is None:
            raise ProviderAccessError("no verified free provider is configured")
        return self.provider.generate(prompt)

    def get_task_record(self, task_id: str) -> dict[str, Any]:
        record = self.state.load().get("tasks", {}).get(task_id)
        if record is None:
            raise KeyError(f"unknown task: {task_id}")
        return record
