"""Regression tests for scheduler concurrency limits."""

from pathlib import Path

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
