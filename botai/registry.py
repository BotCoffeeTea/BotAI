"""Registry and catalogue loading for specialist agent roles."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class AgentRole:
    id: str
    name: str
    group: str
    capabilities: tuple[str, ...]
    enabled: bool = False
    responsibility: str = ""

    def __post_init__(self) -> None:
        if not self.id or not self.name or not self.group:
            raise ValueError("agent id, name, and group are required")
        if not self.capabilities or any(not item.strip() for item in self.capabilities):
            raise ValueError("an agent role must declare non-empty capabilities")


class AgentRegistry:
    """Validated in-memory registry; catalogue roles are disabled by default."""

    def __init__(self) -> None:
        self._roles: dict[str, AgentRole] = {}

    def register(self, role: AgentRole) -> None:
        if role.id in self._roles:
            raise ValueError(f"agent role already registered: {role.id}")
        self._roles[role.id] = role

    def get(self, role_id: str) -> AgentRole:
        try:
            return self._roles[role_id]
        except KeyError as exc:
            raise KeyError(f"unknown agent role: {role_id}") from exc

    def select(self, capabilities: set[str], *, enabled_only: bool = True) -> tuple[AgentRole, ...]:
        return tuple(
            role
            for role in self._roles.values()
            if capabilities.intersection(role.capabilities) and (role.enabled or not enabled_only)
        )

    def all(self) -> tuple[AgentRole, ...]:
        return tuple(self._roles.values())

    @classmethod
    def from_file(cls, path: str | Path) -> AgentRegistry:
        """Load and validate a JSON catalogue without enabling any role implicitly."""
        source = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(source, dict) or set(source) != {"version", "roles"}:
            raise ValueError("catalogue must contain only version and roles")
        if source["version"] != 1 or not isinstance(source["roles"], list):
            raise ValueError("unsupported catalogue version or invalid roles list")
        registry = cls()
        for item in source["roles"]:
            if not isinstance(item, dict):
                raise ValueError("each catalogue role must be an object")
            required = {"id", "name", "group", "capabilities"}
            allowed = required | {"enabled", "responsibility"}
            if not required.issubset(item) or set(item) - allowed:
                raise ValueError("catalogue role has missing or unknown fields")
            capabilities = item["capabilities"]
            if not isinstance(capabilities, list) or not all(
                isinstance(value, str) for value in capabilities
            ):
                raise ValueError("role capabilities must be a list of strings")
            if not isinstance(item["id"], str) or not isinstance(item["name"], str):
                raise ValueError("role id and name must be strings")
            if not isinstance(item["group"], str) or not isinstance(
                item.get("enabled", False), bool
            ):
                raise ValueError("role group must be a string and enabled must be a boolean")
            registry.register(
                AgentRole(
                    id=item["id"],
                    name=item["name"],
                    group=item["group"],
                    capabilities=tuple(capabilities),
                    enabled=item.get("enabled", False),
                    responsibility=item.get("responsibility", ""),
                )
            )
        return registry

    def __len__(self) -> int:
        return len(self._roles)
