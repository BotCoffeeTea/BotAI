"""Bounded task scheduler primitives."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from threading import BoundedSemaphore, Event, Lock
from typing import Any, TypeVar

from botai.policy import validate_budget_policy

T = TypeVar("T")
R = TypeVar("R")

MAX_WORKERS = 4


class Scheduler:
    """Own one executor and bound all submitted, unfinished work globally."""

    def __init__(self, max_workers: int = MAX_WORKERS) -> None:
        if type(max_workers) is not int or not 1 <= max_workers <= MAX_WORKERS:
            message = f"max_workers must be an integer, at least one and no more than {MAX_WORKERS}"
            raise ValueError(message)
        self.max_workers = max_workers
        self._lock = Lock()
        self._submission_slots = BoundedSemaphore(max_workers)
        self._executor: ThreadPoolExecutor | None = None
        self._closed = False
        self._shutdown_complete = Event()
        self._shutdown_error: BaseException | None = None

    @classmethod
    def from_policy(cls, policy: dict[str, Any]) -> Scheduler:
        """Create a scheduler using the validated execution policy ceiling."""
        validate_budget_policy(policy)
        return cls(max_workers=policy["execution"]["max_parallel_tasks"])

    def map(self, function: Callable[[T], R], items: Iterable[T]) -> list[R]:
        """Map in input order while bounding all unfinished submissions."""
        iterator = iter(items)
        pending: dict[Future[R], int] = {}
        completed: dict[int, R] = {}
        next_index = 0
        exhausted = False

        try:
            while len(pending) < self.max_workers and not exhausted:
                try:
                    item = next(iterator)
                except StopIteration:
                    exhausted = True
                    break
                pending[self.submit(function, item)] = next_index
                next_index += 1

            while pending:
                finished, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in finished:
                    index = pending[future]
                    result = future.result()
                    pending.pop(future)
                    completed[index] = result

                while len(pending) < self.max_workers and not exhausted:
                    try:
                        item = next(iterator)
                    except StopIteration:
                        exhausted = True
                        break
                    pending[self.submit(function, item)] = next_index
                    next_index += 1
        except BaseException:
            for future in pending:
                future.cancel()
            raise

        return [completed[index] for index in range(next_index)]

    def submit(self, function: Callable[..., R], *args: object, **kwargs: object) -> Future[R]:
        """Submit work without exceeding the scheduler-wide unfinished-work limit."""
        with self._lock:
            if self._closed:
                raise RuntimeError("scheduler is closed")
        self._submission_slots.acquire()
        try:
            with self._lock:
                if self._closed:
                    raise RuntimeError("scheduler is closed")
                if self._executor is None:
                    self._executor = ThreadPoolExecutor(max_workers=self.max_workers)
                future = self._executor.submit(function, *args, **kwargs)
                future.add_done_callback(self._release_submission_slot)
                return future
        except BaseException:
            self._submission_slots.release()
            raise

    def _release_submission_slot(self, future: Future[Any]) -> None:
        """Release capacity once a submitted future reaches a terminal state."""
        del future
        self._submission_slots.release()

    def close(self) -> None:
        """Stop accepting work and wait until executor shutdown has completed."""
        with self._lock:
            if self._closed:
                executor = None
                wait_for_shutdown = True
            else:
                self._closed = True
                executor = self._executor
                wait_for_shutdown = False

        if wait_for_shutdown:
            self._shutdown_complete.wait()
            if self._shutdown_error is not None:
                raise self._shutdown_error
            return

        try:
            if executor is not None:
                executor.shutdown(wait=True)
        except BaseException as error:
            self._shutdown_error = error
            raise
        finally:
            self._shutdown_complete.set()

    def __enter__(self) -> Scheduler:
        with self._lock:
            if self._closed:
                raise RuntimeError("scheduler is closed")
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.close()
