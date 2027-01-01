"""Bounded task scheduler primitives."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Lock
from typing import Any, TypeVar

from botai.policy import validate_budget_policy

T = TypeVar("T")
R = TypeVar("R")

MAX_WORKERS = 4


class Scheduler:
    """Own one executor so all submitted work shares a hard concurrency ceiling."""

    def __init__(self, max_workers: int = MAX_WORKERS) -> None:
        if type(max_workers) is not int or not 1 <= max_workers <= MAX_WORKERS:
            message = f"max_workers must be an integer, at least one and no more than {MAX_WORKERS}"
            raise ValueError(message)
        self.max_workers = max_workers
        self._lock = Lock()
        self._executor: ThreadPoolExecutor | None = None
        self._closed = False

    @classmethod
    def from_policy(cls, policy: dict[str, Any]) -> Scheduler:
        """Create a scheduler using the validated execution policy ceiling."""
        validate_budget_policy(policy)
        return cls(max_workers=policy["execution"]["max_parallel_tasks"])

    def _get_executor(self) -> ThreadPoolExecutor:
        with self._lock:
            if self._closed:
                raise RuntimeError("scheduler is closed")
            if self._executor is None:
                self._executor = ThreadPoolExecutor(max_workers=self.max_workers)
            return self._executor

    def map(self, function: Callable[[T], R], items: Iterable[T]) -> list[R]:
        """Submit a batch through the shared bounded executor, preserving input order."""
        futures = [self.submit(function, item) for item in items]
        return [future.result() for future in futures]

    def submit(self, function: Callable[..., R], *args: object, **kwargs: object) -> Future[R]:
        """Submit work to the scheduler's shared executor."""
        executor = self._get_executor()
        return executor.submit(function, *args, **kwargs)

    def close(self) -> None:
        """Stop accepting work and wait for submitted work to finish."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            executor = self._executor
        if executor is not None:
            executor.shutdown(wait=True)

    def __enter__(self) -> Scheduler:
        with self._lock:
            if self._closed:
                raise RuntimeError("scheduler is closed")
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.close()
