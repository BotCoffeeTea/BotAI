"""Regression tests for scheduler concurrency limits."""

from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event, Lock, Thread
from time import sleep

import pytest

from botai.policy import load_json
from botai.scheduler import MAX_WORKERS, Scheduler

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("value", [0, -1, MAX_WORKERS + 1, True, 1.5, "2", None])
def test_scheduler_rejects_invalid_worker_limits(value) -> None:
    with pytest.raises(ValueError, match="max_workers"):
        Scheduler(max_workers=value)


@pytest.mark.parametrize("value", [1, 2, MAX_WORKERS])
def test_scheduler_accepts_worker_limits_within_hard_ceiling(value) -> None:
    assert Scheduler(max_workers=value).max_workers == value


def test_scheduler_from_policy_uses_configured_parallel_limit() -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    scheduler = Scheduler.from_policy(policy)
    assert scheduler.max_workers == policy["execution"]["max_parallel_tasks"]


def test_scheduler_from_policy_rejects_policy_above_hard_ceiling() -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    policy["execution"]["max_parallel_tasks"] = MAX_WORKERS + 1
    with pytest.raises(ValueError, match="max_parallel_tasks"):
        Scheduler.from_policy(policy)


def test_scheduler_from_policy_rejects_boolean_worker_limit() -> None:
    policy = load_json(ROOT / "policies" / "budget-policy.json")
    policy["execution"]["max_parallel_tasks"] = True
    with pytest.raises(ValueError, match="max_parallel_tasks"):
        Scheduler.from_policy(policy)


def test_scheduler_map_preserves_input_order_for_iterable() -> None:
    with Scheduler(max_workers=2) as scheduler:
        results = scheduler.map(lambda value: value * 2, (value for value in range(6)))

    assert results == [0, 2, 4, 6, 8, 10]


def test_scheduler_map_never_exceeds_worker_limit() -> None:
    worker_count = 2
    first_workers = Barrier(worker_count)
    guard = Lock()
    active = 0
    maximum_active = 0

    def run(value: int) -> int:
        nonlocal active, maximum_active
        with guard:
            active += 1
            maximum_active = max(maximum_active, active)
        if value < worker_count:
            first_workers.wait(timeout=5)
        sleep(0.01)
        with guard:
            active -= 1
        return value

    with Scheduler(max_workers=worker_count) as scheduler:
        results = scheduler.map(run, range(8))

    assert results == list(range(8))
    assert maximum_active == worker_count


def test_scheduler_close_waits_for_submission_to_finish() -> None:
    entered_submit = Event()
    release_submit = Event()
    shutdown_called = Event()
    submitted: list[Future[str]] = []

    class BlockingExecutor:
        def submit(self, function, *args, **kwargs):
            entered_submit.set()
            if not release_submit.wait(timeout=5):
                raise TimeoutError("test did not release submit")
            future: Future[str] = Future()
            future.set_result(function(*args, **kwargs))
            return future

        def shutdown(self, wait: bool = True) -> None:
            shutdown_called.set()

    scheduler = Scheduler(max_workers=1)
    scheduler._executor = BlockingExecutor()  # type: ignore[assignment]
    submit_thread = Thread(target=lambda: submitted.append(scheduler.submit(lambda: "ok")))
    close_thread = Thread(target=scheduler.close)

    submit_thread.start()
    assert entered_submit.wait(timeout=5)
    close_thread.start()
    try:
        assert not shutdown_called.wait(timeout=0.05)
    finally:
        release_submit.set()
        submit_thread.join(timeout=5)
        close_thread.join(timeout=5)

    assert not submit_thread.is_alive()
    assert not close_thread.is_alive()
    assert submitted[0].result() == "ok"
    assert shutdown_called.is_set()


def test_scheduler_rejects_submit_after_close() -> None:
    scheduler = Scheduler(max_workers=1)
    scheduler.close()

    with pytest.raises(RuntimeError, match="scheduler is closed"):
        scheduler.submit(lambda: None)


def test_concurrent_map_calls_share_the_scheduler_worker_ceiling() -> None:
    worker_count = 2
    first_workers = Barrier(worker_count)
    guard = Lock()
    active = 0
    maximum_active = 0
    first_count = 0

    def run(value: int) -> int:
        nonlocal active, maximum_active, first_count
        with guard:
            active += 1
            maximum_active = max(maximum_active, active)
            first_count += 1
            wait_for_peers = first_count <= worker_count
        if wait_for_peers:
            first_workers.wait(timeout=5)
        sleep(0.01)
        with guard:
            active -= 1
        return value

    with Scheduler(max_workers=worker_count) as scheduler:
        with ThreadPoolExecutor(max_workers=2) as callers:
            first = callers.submit(scheduler.map, run, range(4))
            second = callers.submit(scheduler.map, run, range(10, 14))
            first_results = first.result()
            second_results = second.result()

    assert first_results == [0, 1, 2, 3]
    assert second_results == [10, 11, 12, 13]
    assert maximum_active == worker_count


def test_concurrent_close_calls_wait_for_executor_shutdown() -> None:
    shutdown_entered = Event()
    release_shutdown = Event()
    first_finished = Event()
    second_finished = Event()

    class BlockingExecutor:
        def shutdown(self, wait: bool = True) -> None:
            shutdown_entered.set()
            if not release_shutdown.wait(timeout=5):
                raise TimeoutError("test did not release shutdown")

    scheduler = Scheduler(max_workers=1)
    scheduler._executor = BlockingExecutor()  # type: ignore[assignment]

    first = Thread(target=lambda: (scheduler.close(), first_finished.set()))
    second = Thread(target=lambda: (scheduler.close(), second_finished.set()))

    first.start()
    assert shutdown_entered.wait(timeout=5)
    second.start()
    try:
        assert not second_finished.wait(timeout=0.05)
    finally:
        release_shutdown.set()
        first.join(timeout=5)
        second.join(timeout=5)

    assert not first.is_alive()
    assert not second.is_alive()
    assert first_finished.is_set()
    assert second_finished.is_set()


def test_scheduler_map_refills_worker_when_later_item_finishes_first() -> None:
    release_first = Event()
    second_finished = Event()
    third_started = Event()
    results: list[list[int]] = []

    def run(value: int) -> int:
        if value == 0:
            if not release_first.wait(timeout=5):
                raise TimeoutError("test did not release first item")
        elif value == 1:
            second_finished.set()
        elif value == 2:
            third_started.set()
        return value

    with Scheduler(max_workers=2) as scheduler:
        caller = Thread(target=lambda: results.append(scheduler.map(run, range(3))))
        caller.start()
        try:
            assert second_finished.wait(timeout=5)
            assert third_started.wait(timeout=5)
        finally:
            release_first.set()
            caller.join(timeout=5)

    assert not caller.is_alive()
    assert results == [[0, 1, 2]]



def test_concurrent_close_calls_receive_executor_shutdown_error() -> None:
    shutdown_entered = Event()
    release_shutdown = Event()
    errors: list[BaseException] = []

    class BlockingFailingExecutor:
        def shutdown(self, wait: bool = True) -> None:
            shutdown_entered.set()
            if not release_shutdown.wait(timeout=5):
                raise TimeoutError("test did not release shutdown")
            raise RuntimeError("executor shutdown failed")

    scheduler = Scheduler(max_workers=1)
    scheduler._executor = BlockingFailingExecutor()  # type: ignore[assignment]

    def close_and_capture() -> None:
        try:
            scheduler.close()
        except BaseException as error:
            errors.append(error)

    first = Thread(target=close_and_capture)
    second = Thread(target=close_and_capture)
    first.start()
    assert shutdown_entered.wait(timeout=5)
    second.start()
    try:
        assert second.is_alive()
    finally:
        release_shutdown.set()
        first.join(timeout=5)
        second.join(timeout=5)

    assert not first.is_alive()
    assert not second.is_alive()
    assert len(errors) == 2
    assert all(isinstance(error, RuntimeError) for error in errors)
    assert all(str(error) == "executor shutdown failed" for error in errors)


def test_scheduler_map_cancels_pending_futures_when_one_item_fails() -> None:
    failed: Future[int] = Future()
    pending: Future[int] = Future()

    class ControlledExecutor:
        def __init__(self) -> None:
            self.submissions = 0

        def submit(self, function, *args, **kwargs):
            self.submissions += 1
            if self.submissions == 1:
                failed.set_exception(RuntimeError("task failed"))
                return failed
            return pending

        def shutdown(self, wait: bool = True) -> None:
            return None

    scheduler = Scheduler(max_workers=2)
    scheduler._executor = ControlledExecutor()  # type: ignore[assignment]

    with pytest.raises(RuntimeError, match="task failed"):
        scheduler.map(lambda value: value, [1, 2])

    assert pending.cancelled()
    scheduler.close()


def test_scheduler_map_remains_usable_after_task_failure() -> None:
    def run(value: int) -> int:
        if value == 1:
            raise RuntimeError("expected task failure")
        return value * 10

    with Scheduler(max_workers=2) as scheduler:
        with pytest.raises(RuntimeError, match="expected task failure"):
            scheduler.map(run, [1])

        assert scheduler.map(run, [2, 3]) == [20, 30]


def test_scheduler_submit_bounds_unfinished_work_across_callers() -> None:
    third_submitted = Event()
    futures: list[Future[str]] = []

    class ControlledExecutor:
        def submit(self, function, *args, **kwargs):
            future: Future[str] = Future()
            futures.append(future)
            if len(futures) == 3:
                third_submitted.set()
            return future

        def shutdown(self, wait: bool = True) -> None:
            return None

    scheduler = Scheduler(max_workers=2)
    scheduler._executor = ControlledExecutor()  # type: ignore[assignment]
    first = scheduler.submit(lambda: "first")
    second = scheduler.submit(lambda: "second")
    submitted: list[Future[str]] = []
    caller = Thread(target=lambda: submitted.append(scheduler.submit(lambda: "third")))

    caller.start()
    try:
        assert not third_submitted.wait(timeout=0.05)
        assert len(futures) == 2
        first.set_result("first")
        assert third_submitted.wait(timeout=5)
    finally:
        second.set_result("second")
        if len(futures) == 3 and not futures[2].done():
            futures[2].set_result("third")
        caller.join(timeout=5)

    assert not caller.is_alive()
    assert len(submitted) == 1
    assert submitted[0].result() == "third"
    scheduler.close()



def test_scheduler_rejects_closed_submit_without_waiting_for_capacity() -> None:
    pending: Future[str] = Future()

    class ControlledExecutor:
        def submit(self, function, *args, **kwargs):
            return pending

        def shutdown(self, wait: bool = True) -> None:
            return None

    scheduler = Scheduler(max_workers=1)
    scheduler._executor = ControlledExecutor()  # type: ignore[assignment]
    scheduler.submit(lambda: "pending")
    scheduler.close()

    with pytest.raises(RuntimeError, match="scheduler is closed"):
        scheduler.submit(lambda: "never submitted")

    pending.cancel()
