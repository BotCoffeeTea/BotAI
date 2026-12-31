"""Dependency-aware bounded parallel execution."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import TypeVar

from botai.models import ExecutionPlan, PlanStep

T = TypeVar("T")


class ParallelExecutor:
    """Run ready DAG layers concurrently, respecting dependency completion."""

    def __init__(self, max_workers: int = 4) -> None:
        if max_workers < 1:
            raise ValueError("max_workers must be at least one")
        self.max_workers = max_workers

    def run(
        self, plan: ExecutionPlan, execute: Callable[[PlanStep], T]
    ) -> dict[str, T]:
        pending = {step.id: step for step in plan.steps}
        completed: dict[str, T] = {}
        while pending:
            ready = [
                step for step in pending.values()
                if set(step.depends_on).issubset(completed)
            ]
            if not ready:
                raise RuntimeError("plan cannot make progress")
            with ThreadPoolExecutor(max_workers=min(self.max_workers, len(ready))) as pool:
                futures = {pool.submit(execute, step): step for step in ready}
                layer_results: dict[str, T] = {}
                for future in as_completed(futures):
                    step = futures[future]
                    layer_results[step.id] = future.result()
            completed.update(layer_results)
            for step in ready:
                del pending[step.id]
        return completed
