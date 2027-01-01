"""Bounded task scheduler primitives."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, TypeVar

from botai.policy import validate_budget_policy

T = TypeVar("T")
R = TypeVar("R")

MAX_WORKERS = 4


class Scheduler:
    """Execute independent callables with a hard concurrency ceiling."""

    def __init__(self, max_workers: int = MAX_WORKERS) -> None:
        if type(max_workers) is not int or not 1 <= max_workers <= MAX_WORKERS:
            message = f"max_workers must be an integer, at least one and no more than {MAX_WORKERS}"
            raise ValueError(message)
        self.max_workers = max_workers

    @classmethod
    def from_policy(cls, policy: dict[str, Any]) -> Scheduler:
        """Create a scheduler using the validated execution policy ceiling."""
        validate_budget_policy(policy)
        return cls(max_workers=policy["execution"]["max_parallel_tasks"])

    def map(self, function: Callable[[T], R], items: Iterable[T]) -> list[R]:
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            return list(executor.map(function, items))

    def submit(self, function: Callable[..., R], *args: object, **kwargs: object) -> Future[R]:
        """Submit one task; caller owns and must close the returned executor."""
        executor = ThreadPoolExecutor(max_workers=self.max_workers)
        future = executor.submit(function, *args, **kwargs)
        future.add_done_callback(lambda _: executor.shutdown(wait=False))
        return future
