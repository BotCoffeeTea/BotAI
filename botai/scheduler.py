"""Bounded task scheduler primitives."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import TypeVar

T = TypeVar("T")
R = TypeVar("R")


class Scheduler:
    """Execute independent callables with a hard concurrency ceiling."""

    def __init__(self, max_workers: int = 4) -> None:
        if max_workers < 1:
            raise ValueError("max_workers must be at least one")
        self.max_workers = max_workers

    def map(self, function: Callable[[T], R], items: Iterable[T]) -> list[R]:
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            return list(executor.map(function, items))

    def submit(self, function: Callable[..., R], *args: object, **kwargs: object) -> Future[R]:
        """Submit one task; caller owns and must close the returned executor."""
        executor = ThreadPoolExecutor(max_workers=self.max_workers)
        future = executor.submit(function, *args, **kwargs)
        future.add_done_callback(lambda _: executor.shutdown(wait=False))
        return future
