"""Isolated local workspaces for independent development tasks."""

from __future__ import annotations

import re
from pathlib import Path


class WorkspaceManager:
    """Create one directory per task beneath a configured workspace root."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def create(self, task_id: str) -> Path:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", task_id):
            raise ValueError("task_id contains unsupported characters")
        target = (self.root / task_id).resolve()
        if target.parent != self.root:
            raise ValueError("workspace path escapes configured root")
        target.mkdir(parents=True, exist_ok=True)
        return target
