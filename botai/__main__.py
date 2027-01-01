"""Command-line policy checks and read-only task inspection."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from botai.policy import (
    load_json,
    validate_budget_policy,
    validate_permissions_policy,
    validate_quality_gates_policy,
)
from botai.state import StateStore


def _task_summary(task_id: str, record: Any) -> dict[str, Any]:
    """Return a safe summary even when persisted task data is malformed."""
    if not isinstance(record, dict):
        record = {}
    task = record.get("task")
    execution = record.get("execution")
    plan = record.get("plan")
    task = task if isinstance(task, dict) else {}
    execution = execution if isinstance(execution, dict) else {}
    plan = plan if isinstance(plan, dict) else {}
    steps = plan.get("steps")
    completed = execution.get("completed_steps")
    attempts = execution.get("attempts", 0)
    return {
        "task_id": task_id,
        "status": task.get("status", "invalid"),
        "step_count": len(steps) if isinstance(steps, list) else 0,
        "completed_step_count": len(completed) if isinstance(completed, list) else 0,
        "failed_step": execution.get("failed_step"),
        "attempts": attempts if isinstance(attempts, int) and not isinstance(attempts, bool) else 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(prog="botai")
    parser.add_argument(
        "--check-policy", action="store_true", help="validate all governance policies"
    )
    parser.add_argument("--list-tasks", action="store_true", help="list persisted task summaries")
    parser.add_argument("--task-id", help="inspect one persisted task by ID")
    parser.add_argument(
        "--state-file",
        type=Path,
        default=Path(".botai/state.json"),
        help="path to the local JSON state file (default: .botai/state.json)",
    )
    args = parser.parse_args()

    if args.check_policy:
        root = Path(__file__).resolve().parents[1]
        policies = root / "policies"
        validate_budget_policy(load_json(policies / "budget-policy.json"))
        validate_permissions_policy(load_json(policies / "permissions-policy.json"))
        validate_quality_gates_policy(load_json(policies / "quality-gates.json"))
        print("BotAI policies: valid (free-only, least-privilege, quality gates)")
        return 0

    if args.list_tasks or args.task_id:
        try:
            state = StateStore(args.state_file).load()
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            parser.error(f"cannot read state file: {exc}")
        tasks = state.get("tasks", {})
        if not isinstance(tasks, dict):
            parser.error("state file 'tasks' field must be an object")
        if args.task_id:
            if args.task_id not in tasks:
                parser.error(f"unknown task: {args.task_id}")
            print(json.dumps(_task_summary(args.task_id, tasks[args.task_id]), indent=2))
            return 0
        summaries = [
            _task_summary(task_id, record)
            for task_id, record in sorted(tasks.items())
        ]
        print(json.dumps(summaries, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
