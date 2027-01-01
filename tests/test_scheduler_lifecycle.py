"""Scheduler lifecycle and global concurrency regression tests."""

from threading import Event, Lock, Thread

import pytest

from botai.scheduler import Scheduler


def test_scheduler_submit_shares_global_worker_limit() -> None:
    scheduler = Scheduler(max_workers=2)
    lock = Lock()
    release = Event()
    started = Event()
    active = 0
    peak = 0

    def work() -> None:
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
            if active == 2:
                started.set()
        release.wait(timeout=3)
        with lock:
            active -= 1

    futures = [scheduler.submit(work) for _ in range(8)]
    assert started.wait(timeout=3)
    with lock:
        assert peak == 2
    release.set()
    for future in futures:
        future.result(timeout=3)
    scheduler.close()


def test_scheduler_map_preserves_order() -> None:
    with Scheduler(max_workers=2) as scheduler:
        assert scheduler.map(lambda value: value * 2, [3, 1, 2]) == [6, 2, 4]


def test_scheduler_map_bounds_pending_submissions() -> None:
    scheduler = Scheduler(max_workers=2)
    release = Event()
    started = Event()
    consumed = 0
    lock = Lock()
    results: list[list[int]] = []

    def items():
        nonlocal consumed
        for value in range(10):
            with lock:
                consumed += 1
            yield value

    def work(value: int) -> int:
        if value == 1:
            started.set()
        release.wait(timeout=3)
        return value

    worker = Thread(target=lambda: results.append(scheduler.map(work, items())))
    worker.start()
    try:
        assert started.wait(timeout=3)
        with lock:
            assert consumed == 2
    finally:
        release.set()
        worker.join(timeout=3)
        scheduler.close()

    assert not worker.is_alive()
    assert results == [list(range(10))]


def test_scheduler_close_is_idempotent() -> None:
    scheduler = Scheduler(max_workers=1)
    scheduler.close()
    scheduler.close()
    with pytest.raises(RuntimeError, match="closed"):
        scheduler.submit(lambda: None)


def test_scheduler_context_manager_closes_executor() -> None:
    scheduler = Scheduler(max_workers=1)
    with scheduler:
        assert scheduler.submit(lambda: "done").result(timeout=2) == "done"
    with pytest.raises(RuntimeError, match="closed"):
        scheduler.submit(lambda: None)
