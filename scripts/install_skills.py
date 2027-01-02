"""Command-line entry point for the BotAI skill installer."""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    """Load the repository package and run the skill installer."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from botai.skill_installer import main as installer_main

    return installer_main()


if __name__ == "__main__":
    raise SystemExit(main())
