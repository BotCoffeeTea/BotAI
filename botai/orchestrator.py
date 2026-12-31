"""Orchestration facade for plans, durable state, and guarded inference."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from botai.models import ExecutionPlan, PlanStep, Task, TaskStatus
from botai.provider import GuardedProvider, ProviderAccessError
from botai.registry import AgentRegistry
from botai.state import StateStore


class Orchestrator:
    """Coordinates task state; execution callbacks are explicitly supplied by callers."""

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
            "execution": {"completed_steps": [], "failed_step": None},
        }
        self.state.save(data)

    def run_inference(self, prompt: str) -> str:
        """Dispatch one model request only through the free-only provider guard."""
        if self.provider is None:
            raise ProviderAccessError("no verified free provider is configured")
        return self.provider.generate(prompt)

    def execute_task(self, task_id: str, execute_step: Callable[[PlanStep], object]) -> None:
        """Execute a stored DAG sequentially and persist progress after each step.

        Step handlers are supplied by trusted application code; task data cannot
        select arbitrary functions. A failed step marks the task failed and stops
        dependent work. Completed handlers are not automatically replayed.
        """
        data = self.state.load()
        record = data.get("tasks", {}).get(task_id)
        if record is None:
            raise KeyError(f"unknown task: {task_id}")
        task_record = record["task"]
        status = TaskStatus(task_record["status"])
        if status not in {TaskStatus.QUEUED, TaskStatus.PLANNED}:
            raise ValueError(f"task cannot run from status: {status.value}")

        steps = tuple(
            PlanStep(item["id"], item["description"], tuple(item["depends_on"]))
            for item in record["plan"]["steps"]
        )
        plan = ExecutionPlan(task_id, steps)
        completed = set(record.get("execution", {}).get("completed_steps", []))
        pending = {step.id: step for step in plan.steps if step.id not in completed}
        task_record["status"] = TaskStatus.RUNNING.value
        self.state.save(data)

        try:
            while pending:
                ready = [
                    step for step in pending.values()
                    if set(step.depends_on).issubset(completed)
                ]
                if not ready:
                    raise RuntimeError("task execution cannot make progress")
                step = ready[0]
                execute_step(step)
                completed.add(step.id)
                del pending[step.id]
                record["execution"]["completed_steps"] = [
                    item.id for item in plan.steps if item.id in completed
                ]
                self.state.save(data)
        except Exception as exc:
            task_record["status"] = TaskStatus.FAILED.value
            record["execution"]["failed_step"] = step.id if "step" in locals() else None
            record["execution"]["error_type"] = type(exc).__name__
            self.state.save(data)
            raise

        task_record["status"] = TaskStatus.COMPLETED.value
        record["execution"]["failed_step"] = None
        self.state.save(data)

    def get_task_record(self, task_id: str) -> dict[str, Any]:
        record = self.state.load().get("tasks", {}).get(task_id)
        if record is None:
            raise KeyError(f"unknown task: {task_id}")
        return record
