"""Phase 2 agent catalogue and registry tests."""

# Ruff's import sorter disagrees with the repository's mixed stdlib/pytest/first-party grouping.
# Keep the explicit groups below readable and suppress only I001 for this test module.
# ruff: noqa: I001

from pathlib import Path

import pytest

from botai.registry import AgentRegistry


ROOT = Path(__file__).resolve().parents[1]


def test_catalogue_loads_all_24_roles_disabled_by_default() -> None:
    registry = AgentRegistry.from_file(ROOT / "agents" / "catalogue.json")
    assert len(registry) == 24
    assert len({role.id for role in registry.all()}) == 24
    assert all(not role.enabled for role in registry.all())
    assert registry.get("chief-orchestrator").group == "executive"


def test_catalogue_selects_by_capability_when_disabled_roles_included() -> None:
    registry = AgentRegistry.from_file(ROOT / "agents" / "catalogue.json")
    assert registry.select({"security-review"}) == ()
    matches = registry.select({"security-review"}, enabled_only=False)
    assert [role.id for role in matches] == ["security-engineer"]


def test_catalogue_rejects_duplicate_ids(tmp_path: Path) -> None:
    path = tmp_path / "catalogue.json"
    path.write_text(
        '{"version":1,"roles":['
        '{"id":"test-role","name":"Test","group":"quality","capabilities":["test"]},'
        '{"id":"test-role","name":"Duplicate","group":"quality","capabilities":["test"]}'
        ']}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="already registered"):
        AgentRegistry.from_file(path)


def test_catalogue_rejects_unknown_fields(tmp_path: Path) -> None:
    path = tmp_path / "catalogue.json"
    path.write_text(
        '{"version":1,"roles":['
        '{"id":"test-role","name":"Test","group":"quality","capabilities":["test"],"unsafe":true}'
        ']}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="unknown fields"):
        AgentRegistry.from_file(path)
