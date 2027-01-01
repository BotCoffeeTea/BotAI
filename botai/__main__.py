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
from botai.result_store import TaskAgentResultStore
from botai.state import StateStore


def _positive_int(value: str) -> int:
    """Parse a positive integer for bounded CLI result inspection."""
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a positive integer") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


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


def _result_summary(record: dict[str, Any]) -> dict[str, Any]:
    """Return result metadata without exposing the generated response text."""
    result = record["result"]
    return {
        "record_id": record["record_id"],
        "task_id": result["task_id"],
        "role_id": result["role_id"],
        "step_id": result["step_id"],
        "generated_at": result["generated_at"],
        "stored_at": record["stored_at"],
        "idempotency_key_present": record["idempotency_key"] is not None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(prog="botai")
    parser.add_argument(
        "--check-policy", action="store_true", help="validate all governance policies"
    )
    parser.add_argument("--list-tasks", action="store_true", help="list persisted task summaries")
    parser.add_argument("--task-id", help="inspect one persisted task by ID")
    parser.add_argument(
        "--list-agent-results",
        action="store_true",
        help="list safe metadata for stored agent results",
    )
    parser.add_argument("--result-id", help="inspect one stored result by record ID")
    parser.add_argument("--result-task-id", help="filter stored results by task ID")
    parser.add_argument("--result-role-id", help="filter stored results by agent role ID")
    parser.add_argument("--result-step-id", help="filter stored results by plan step ID")
    parser.add_argument(
        "--result-limit",
        type=_positive_int,
        default=100,
        help="maximum number of newest matching results to show (default: 100)",
    )
    parser.add_argument(
        "--result-file",
        type=Path,
        default=Path(".botai/results.jsonl"),
        help="path to the local result JSONL file (default: .botai/results.jsonl)",
    )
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

    if (
        args.list_agent_results
        or args.result_id
        or args.result_task_id
        or args.result_role_id
        or args.result_step_id
    ):
        try:
            records = TaskAgentResultStore(args.result_file).list(
                task_id=args.result_task_id,
                role_id=args.result_role_id,
                step_id=args.result_step_id,
                limit=args.result_limit,
                record_id=args.result_id,
            )
        except (OSError, UnicodeError, ValueError) as exc:
            parser.error(f"cannot read result file: {exc}")
        print(json.dumps([_result_summary(record) for record in records], indent=2))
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
