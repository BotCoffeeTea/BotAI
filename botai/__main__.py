"""Minimal command-line entry point for the foundation phase."""

from __future__ import annotations

import argparse
from pathlib import Path

from botai.policy import load_json, validate_budget_policy


def main() -> int:
    parser = argparse.ArgumentParser(prog="botai")
    parser.add_argument("--check-policy", action="store_true", help="validate free-only policy")
    args = parser.parse_args()
    if args.check_policy:
        root = Path(__file__).resolve().parents[1]
        validate_budget_policy(load_json(root / "policies" / "budget-policy.json"))
        print("BotAI policy: valid (free-only)")
    else:
        parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
