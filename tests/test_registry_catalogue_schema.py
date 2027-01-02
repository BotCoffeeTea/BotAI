"""Focused coverage for strict agent catalogue schema validation."""

import pytest

from botai.registry import AgentRegistry


@pytest.mark.parametrize(
    "document",
    [
        "[]",
        '{"version":1,"roles":[],"extra":true}',
    ],
)
def test_catalogue_rejects_invalid_top_level_shape(tmp_path, document):
    path = tmp_path / "catalogue.json"
    path.write_text(document, encoding="utf-8")

    with pytest.raises(ValueError, match="catalogue must contain only"):
        AgentRegistry.from_file(path)


def test_catalogue_rejects_non_object_role(tmp_path):
    path = tmp_path / "catalogue.json"
    path.write_text('{"version":1,"roles":[null]}', encoding="utf-8")

    with pytest.raises(ValueError, match="each catalogue role must be an object"):
        AgentRegistry.from_file(path)


@pytest.mark.parametrize(
    "role",
    [
        {"id": "planner", "name": "Planner", "group": "architecture"},
        {
            "id": "planner",
            "name": "Planner",
            "group": "architecture",
            "capabilities": ["planning"],
            "unexpected": True,
        },
    ],
)
def test_catalogue_rejects_missing_or_unknown_role_fields(tmp_path, role):
    import json

    path = tmp_path / "catalogue.json"
    path.write_text(json.dumps({"version": 1, "roles": [role]}), encoding="utf-8")

    with pytest.raises(ValueError, match="catalogue role has missing or unknown fields"):
        AgentRegistry.from_file(path)


@pytest.mark.parametrize("capabilities", ["planning", [1], None])
def test_catalogue_rejects_invalid_capability_list(tmp_path, capabilities):
    import json

    path = tmp_path / "catalogue.json"
    role = {
        "id": "planner",
        "name": "Planner",
        "group": "architecture",
        "capabilities": capabilities,
    }
    path.write_text(json.dumps({"version": 1, "roles": [role]}), encoding="utf-8")

    with pytest.raises(ValueError, match="role capabilities must be a list of strings"):
        AgentRegistry.from_file(path)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("id", 1, "role id and name must be strings"),
        ("name", None, "role id and name must be strings"),
        ("group", 1, "role group must be a string"),
        ("enabled", "yes", "role group must be a string and enabled must be a boolean"),
    ],
)
def test_catalogue_rejects_invalid_role_scalar_types(tmp_path, field, value, message):
    import json

    path = tmp_path / "catalogue.json"
    role = {
        "id": "planner",
        "name": "Planner",
        "group": "architecture",
        "capabilities": ["planning"],
        field: value,
    }
    path.write_text(json.dumps({"version": 1, "roles": [role]}), encoding="utf-8")

    with pytest.raises(ValueError, match=message):
        AgentRegistry.from_file(path)
