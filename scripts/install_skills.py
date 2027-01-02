"""Command-line entry point for the BotAI skill installer."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    installer = importlib.import_module("botai.skill_installer")
    raise SystemExit(installer.main())
