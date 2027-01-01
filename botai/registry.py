"""Registry and catalogue loading for specialist agent roles."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def _reject_nonstandard_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant: {value}")


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


@dataclass(frozen=True, slots=True)
class AgentRole:
    id: str
    name: str
    group: str
    capabilities: tuple[str, ...]
    enabled: bool = False
    responsibility: str = ""

    def __post_init__(self) -> None:
        for field_name in ("id", "name", "group"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"agent {field_name} must be a non-empty string")
        if not isinstance(self.capabilities, tuple) or not self.capabilities:
            raise ValueError("agent capabilities must be a non-empty tuple of strings")
        if any(not isinstance(item, str) or not item.strip() for item in self.capabilities):
            raise ValueError("agent capabilities must contain non-empty strings")
        if len(set(self.capabilities)) != len(self.capabilities):
            raise ValueError("agent capabilities must be unique")
        if type(self.enabled) is not bool:
            raise ValueError("agent enabled must be a boolean")
        if not isinstance(self.responsibility, str):
            raise ValueError("agent responsibility must be a string")


class AgentRegistry:
    """Validated in-memory registry; catalogue roles are disabled by default."""

    def __init__(self) -> None:
        self._roles: dict[str, AgentRole] = {}

    def register(self, role: AgentRole) -> None:
        if not isinstance(role, AgentRole):
            raise ValueError("role must be an AgentRole instance")
        if role.id in self._roles:
            raise ValueError(f"agent role already registered: {role.id}")
        self._roles[role.id] = role

    def get(self, role_id: str) -> AgentRole:
        if not isinstance(role_id, str) or not role_id.strip():
            raise ValueError("role_id must be a non-empty string")
        try:
            return self._roles[role_id]
        except KeyError as exc:
            raise KeyError(f"unknown agent role: {role_id}") from exc

    def select(self, capabilities: set[str], *, enabled_only: bool = True) -> tuple[AgentRole, ...]:
        if not isinstance(capabilities, set) or any(
            not isinstance(item, str) or not item.strip() for item in capabilities
        ):
            raise ValueError("capabilities must be a set of non-empty strings")
        if type(enabled_only) is not bool:
            raise ValueError("enabled_only must be a boolean")
        return tuple(
            role
            for role in self._roles.values()
            if capabilities.intersection(role.capabilities) and (role.enabled or not enabled_only)
        )

    def all(self) -> tuple[AgentRole, ...]:
        return tuple(self._roles.values())

    @classmethod
    def from_file(cls, path: str | Path) -> AgentRegistry:
        """Load strict UTF-8 JSON and validate a catalogue without enabling roles implicitly."""
        if not isinstance(path, (str, Path)) or (isinstance(path, str) and not path.strip()):
            raise ValueError("catalogue path must be a non-empty string or Path")
        try:
            source = json.loads(
                Path(path).read_text(encoding="utf-8"),
                parse_constant=_reject_nonstandard_constant,
                object_pairs_hook=_reject_duplicate_keys,
            )
        except (OSError, json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            raise ValueError(
                "cannot read catalogue: expected an accessible strict UTF-8 JSON file"
            ) from exc
        if not isinstance(source, dict) or set(source) != {"version", "roles"}:
            raise ValueError("catalogue must contain only version and roles")
        if type(source["version"]) is not int or source["version"] != 1 or not isinstance(
            source["roles"], list
        ):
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
