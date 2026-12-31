"""Registry for specialist role definitions."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AgentRole:
    id: str
    name: str
    group: str
    capabilities: tuple[str, ...]
    enabled: bool = False

    def __post_init__(self) -> None:
        if not self.id or not self.name or not self.group:
            raise ValueError("agent id, name, and group are required")
        if not self.capabilities:
            raise ValueError("an agent role must declare at least one capability")


class AgentRegistry:
    """In-memory registry; persistent loading is added in a later phase."""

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

    def __len__(self) -> int:
        return len(self._roles)
