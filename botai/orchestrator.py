"""Orchestration facade for plans, durable state, and guarded inference."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from botai.agent_runtime import AgentRuntime
from botai.models import ExecutionPlan, PlanStep, Task, TaskAgentResult, TaskStatus
from botai.provider import GuardedProvider, ProviderAccessError
from botai.registry import AgentRegistry
from botai.result_store import TaskAgentResultStore
from botai.scheduler import Scheduler
from botai.state import StateStore


class Orchestrator:
    """Coordinates task state and exposes role-scoped guarded inference."""

    def __init__(
        self,
        registry: AgentRegistry,
        state: StateStore,
        provider: GuardedProvider | None = None,
        scheduler: Scheduler | None = None,
        result_store: TaskAgentResultStore | None = None,
    ) -> None:
        if not isinstance(registry, AgentRegistry):
            raise ValueError("registry must be an AgentRegistry instance")
        if not isinstance(state, StateStore):
            raise ValueError("state must be a StateStore instance")
        if provider is not None and not isinstance(provider, GuardedProvider):
            raise ValueError("provider must be a GuardedProvider instance or None")
        if scheduler is not None and not isinstance(scheduler, Scheduler):
            raise ValueError("scheduler must be a Scheduler instance or None")
        if result_store is not None and not isinstance(result_store, TaskAgentResultStore):
            raise ValueError("result_store must be a TaskAgentResultStore instance or None")

        self.registry = registry
        self.state = state
        self.provider = provider
        self.result_store = result_store
        self.agent_runtime = AgentRuntime(registry, self.run_inference)
        self._owns_scheduler = scheduler is None
        self.scheduler = scheduler if scheduler is not None else Scheduler(max_workers=1)

    def close(self) -> None:
        """Close the internally created scheduler; injected schedulers remain caller-owned."""
        if self._owns_scheduler:
            self.scheduler.close()

    def __enter__(self) -> Orchestrator:
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.close()

    @staticmethod
    def _task_records(data: dict[str, Any]) -> dict[str, Any]:
        records = data.get("tasks", {})
        if not isinstance(records, dict):
            raise ValueError("state tasks must be an object")
        return records

    @staticmethod
    def _validate_record(task_id: str, record: Any) -> dict[str, Any]:
        if not isinstance(record, dict):
            raise ValueError("task record must be an object")
        task = record.get("task")
        plan = record.get("plan")
        execution = record.get("execution")
        if not isinstance(task, dict):
            raise ValueError("task record task must be an object")
        if not isinstance(plan, dict):
            raise ValueError("task record plan must be an object")
        if not isinstance(execution, dict):
            raise ValueError("task record execution must be an object")
        if task.get("id") != task_id or plan.get("task_id") != task_id:
            raise ValueError("task record IDs do not match")
        if not isinstance(task.get("title"), str) or not task["title"].strip():
            raise ValueError("task title must be a non-empty string")
        if not isinstance(task.get("description"), str):
            raise ValueError("task description must be a string")
        if not isinstance(task.get("status"), str):
            raise ValueError("task status must be a string")
        raw_steps = plan.get("steps")
        if not isinstance(raw_steps, list):
            raise ValueError("plan steps must be a list")
        for item in raw_steps:
            if not isinstance(item, dict):
                raise ValueError("plan step must be an object")
            if not isinstance(item.get("id"), str) or not isinstance(item.get("description"), str):
                raise ValueError("plan step id and description must be strings")
            dependencies = item.get("depends_on")
            if not isinstance(dependencies, list) or not all(
                isinstance(value, str) for value in dependencies
            ):
                raise ValueError("plan step dependencies must be a list of strings")
        completed = execution.get("completed_steps")
        if not isinstance(completed, list) or not all(
            isinstance(value, str) for value in completed
        ):
            raise ValueError("execution completed_steps must be a list of strings")
        attempts = execution.get("attempts")
        if isinstance(attempts, bool) or not isinstance(attempts, int) or attempts < 0:
            raise ValueError("execution attempts must be a non-negative integer")
        failed_step = execution.get("failed_step")
        if failed_step is not None and not isinstance(failed_step, str):
            raise ValueError("execution failed_step must be a string or null")
        return record

    def enqueue(self, task: Task, plan: ExecutionPlan) -> None:
        if not isinstance(task, Task):
            raise ValueError("task must be a Task instance")
        if not isinstance(plan, ExecutionPlan):
            raise ValueError("plan must be an ExecutionPlan instance")
        if task.id != plan.task_id:
            raise ValueError("task and plan IDs must match")
        for role_id in task.agent_ids:
            self.registry.get(role_id)
        def add_task(data: dict[str, Any]) -> None:
            data.setdefault("tasks", {})
            tasks = self._task_records(data)
            if task.id in tasks:
                raise ValueError(f"task already exists: {task.id}")
            tasks[task.id] = {
                "task": {**asdict(task), "status": task.status.value},
                "plan": {
                    "task_id": plan.task_id,
                    "steps": [asdict(step) for step in plan.steps],
                },
                "execution": {
                    "completed_steps": [],
                    "failed_step": None,
                    "attempts": 0,
                },
            }

        self.state.update(add_task)

    def run_inference(self, prompt: str) -> str:
        """Dispatch one model request only through the free-only provider guard."""
        if self.provider is None:
            raise ProviderAccessError("no verified free provider is configured")
        return self.provider.generate(prompt)

    def run_agent(self, role_id: str, task_prompt: str) -> str:
        """Run one enabled specialist role through the guarded provider path."""
        return self.agent_runtime.run(role_id, task_prompt)

    def run_task_agent_result(
        self, task_id: str, role_id: str, step_id: str
    ) -> TaskAgentResult:
        """Return validated metadata and text for one task-step inference."""
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("task_id must be a non-empty string")
        if not isinstance(role_id, str) or not role_id.strip():
            raise ValueError("role_id must be a non-empty string")
        if not isinstance(step_id, str) or not step_id.strip():
            raise ValueError("step_id must be a non-empty string")

        record = self.get_task_record(task_id)
        task = record["task"]
        assigned_roles = task.get("agent_ids", [])
        if not isinstance(assigned_roles, list) or not all(
            isinstance(item, str) for item in assigned_roles
        ):
            raise ValueError("stored task agent_ids must be a list of strings")
        if role_id not in assigned_roles:
            raise ValueError(f"agent role is not assigned to task: {role_id}")

        selected_step = next(
            (item for item in record["plan"]["steps"] if item["id"] == step_id),
            None,
        )
        if selected_step is None:
            raise KeyError(f"unknown step for task {task_id}: {step_id}")

        prompt = (
            f"Task title: {task['title']}\n"
            f"Task description: {task['description']}\n"
            f"Step ID: {selected_step['id']}\n"
            f"Step description: {selected_step['description']}\n"
            "Provide a recommendation and verification criteria for this step. "
            "Do not claim to have executed it or changed any files."
        )
        response = self.run_agent(role_id, prompt)
        return TaskAgentResult(task_id, role_id, step_id, response)

    def persist_task_agent_result(
        self, result: TaskAgentResult, *, idempotency_key: str | None = None
    ) -> dict[str, Any]:
        """Persist one result only when a store was explicitly injected by the caller."""
        if self.result_store is None:
            raise RuntimeError("no task-agent result store is configured")
        if not isinstance(result, TaskAgentResult):
            raise ValueError("result must be a TaskAgentResult instance")
        return self.result_store.append(result, idempotency_key=idempotency_key)

    def list_task_agent_results(
        self,
        task_id: str | None = None,
        role_id: str | None = None,
        step_id: str | None = None,
    ) -> tuple[dict[str, Any], ...]:
        """List validated stored results; requires an explicitly injected store."""
        if self.result_store is None:
            raise RuntimeError("no task-agent result store is configured")
        return self.result_store.list(task_id=task_id, role_id=role_id, step_id=step_id)

    def run_task_agent(self, task_id: str, role_id: str, step_id: str) -> str:
        """Return the response text, preserving the original string API."""
        return self.run_task_agent_result(task_id, role_id, step_id).response

    def execute_task(
        self,
        task_id: str,
        execute_step: Callable[[PlanStep], object],
        *,
        resume: bool = False,
    ) -> None:
        """Execute one task without allowing overlapping runs in this process."""
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("task_id must be a non-empty string")
        from botai.task_locks import lock_for_task

        with lock_for_task(self.state.path, task_id):
            self._execute_task_locked(task_id, execute_step, resume=resume)

    def _execute_task_locked(
        self,
        task_id: str,
        execute_step: Callable[[PlanStep], object],
        *,
        resume: bool = False,
    ) -> None:
        """Execute a stored DAG using atomic, task-scoped state checkpoints.

        Resumption skips persisted completed steps. The caller must ensure handlers
        are idempotent because a process may stop after a handler's side effect but
        before its completion checkpoint is saved.
        """
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("task_id must be a non-empty string")
        if not callable(execute_step):
            raise ValueError("execute_step must be callable")
        if type(resume) is not bool:
            raise ValueError("resume must be a boolean")

        def claim(data: dict[str, Any]) -> tuple[ExecutionPlan, set[str]]:
            records = self._task_records(data)
            if task_id not in records:
                raise KeyError(f"unknown task: {task_id}")
            record = self._validate_record(task_id, records[task_id])
            task_record = record["task"]
            try:
                status = TaskStatus(task_record["status"])
            except ValueError as exc:
                raise ValueError("task record contains an unknown status") from exc
            resumable = {TaskStatus.RUNNING, TaskStatus.FAILED}
            if status not in {TaskStatus.QUEUED, TaskStatus.PLANNED}:
                if not resume or status not in resumable:
                    raise ValueError(f"task cannot run from status: {status.value}")

            try:
                steps = tuple(
                    PlanStep(item["id"], item["description"], tuple(item["depends_on"]))
                    for item in record["plan"]["steps"]
                )
                plan = ExecutionPlan(task_id, steps)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"stored execution plan is invalid: {exc}") from exc

            execution = record["execution"]
            completed_list = execution["completed_steps"]
            known_ids = {step.id for step in plan.steps}
            completed = set(completed_list)
            if len(completed) != len(completed_list) or not completed.issubset(known_ids):
                raise ValueError("execution checkpoint contains invalid completed step IDs")
            for item in plan.steps:
                if item.id in completed and not set(item.depends_on).issubset(completed):
                    raise ValueError("execution checkpoint violates step dependencies")

            task_record["status"] = TaskStatus.RUNNING.value
            execution["failed_step"] = None
            execution["attempts"] += 1
            return plan, completed

        plan, completed = self.state.update(claim)
        pending = {item.id: item for item in plan.steps if item.id not in completed}
        step: PlanStep | None = None
        try:
            while pending:
                ready = [
                    item for item in pending.values()
                    if set(item.depends_on).issubset(completed)
                ]
                if not ready:
                    raise RuntimeError("task execution cannot make progress")

                def run_ready(item: PlanStep) -> tuple[str, Exception | None]:
                    try:
                        execute_step(item)
                    except Exception as exc:
                        return item.id, exc
                    return item.id, None

                results = self.scheduler.map(run_ready, ready)
                first_error: Exception | None = None
                for step_id, error in results:
                    if error is not None:
                        if first_error is None:
                            first_error = error
                        continue

                    def checkpoint(data: dict[str, Any], completed_step_id: str = step_id) -> None:
                        records = self._task_records(data)
                        current = self._validate_record(task_id, records[task_id])
                        if current["task"]["status"] != TaskStatus.RUNNING.value:
                            raise RuntimeError("task status changed during execution")
                        current_completed = current["execution"]["completed_steps"]
                        if completed_step_id not in current_completed:
                            current_completed.append(completed_step_id)

                    self.state.update(checkpoint)
                    completed.add(step_id)
                    del pending[step_id]

                if first_error is not None:
                    failed = next(item for item in ready if item.id not in completed)
                    step = failed
                    raise first_error
        except Exception as exc:
            error_type = type(exc).__name__

            def mark_failed(data: dict[str, Any]) -> None:
                records = self._task_records(data)
                current = self._validate_record(task_id, records[task_id])
                current["task"]["status"] = TaskStatus.FAILED.value
                current["execution"]["failed_step"] = step.id if step is not None else None
                current["execution"]["error_type"] = error_type

            self.state.update(mark_failed)
            raise

        def mark_completed(data: dict[str, Any]) -> None:
            records = self._task_records(data)
            current = self._validate_record(task_id, records[task_id])
            if current["task"]["status"] != TaskStatus.RUNNING.value:
                raise RuntimeError("task status changed before completion")
            current["task"]["status"] = TaskStatus.COMPLETED.value
            current["execution"]["failed_step"] = None
            current["execution"].pop("error_type", None)

        self.state.update(mark_completed)

    def get_task_record(self, task_id: str) -> dict[str, Any]:
        """Return a validated task record for a non-empty string identifier."""
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("task_id must be a non-empty string")
        records = self._task_records(self.state.load())
        if task_id not in records:
            raise KeyError(f"unknown task: {task_id}")
        return self._validate_record(task_id, records[task_id])
