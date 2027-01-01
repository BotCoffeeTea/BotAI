"""Regression tests for public agent registry input contracts."""

import pytest

from botai.registry import AgentRegistry, AgentRole


def valid_role(**changes):
    values = {
        "id": "planner",
        "name": "Planner",
        "group": "architecture",
        "capabilities": ("planning",),
    }
    values.update(changes)
    return AgentRole(**values)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("id", None, "agent id"),
        ("name", "", "agent name"),
        ("group", 1, "agent group"),
        ("capabilities", ["planning"], "non-empty tuple"),
        ("capabilities", (), "non-empty tuple"),
        ("capabilities", ("planning", 1), "non-empty strings"),
        ("capabilities", ("planning", "planning"), "must be unique"),
        ("enabled", 1, "enabled must be a boolean"),
        ("responsibility", None, "responsibility must be a string"),
    ],
)
def test_agent_role_rejects_invalid_fields(field, value, message):
    with pytest.raises(ValueError, match=message):
        valid_role(**{field: value})


def test_registry_rejects_non_role_registration():
    with pytest.raises(ValueError, match="AgentRole"):
        AgentRegistry().register({"id": "planner"})


@pytest.mark.parametrize("role_id", [None, "", " "])
def test_registry_get_rejects_invalid_role_id(role_id):
    with pytest.raises(ValueError, match="role_id"):
        AgentRegistry().get(role_id)


@pytest.mark.parametrize("capabilities", [None, ["planning"], {1}, {""}])
def test_registry_select_rejects_invalid_capabilities(capabilities):
    with pytest.raises(ValueError, match="capabilities"):
        AgentRegistry().select(capabilities)


def test_registry_select_rejects_non_boolean_enabled_only():
    with pytest.raises(ValueError, match="enabled_only"):
        AgentRegistry().select({"planning"}, enabled_only=1)


def test_registry_select_preserves_disabled_by_default():
    registry = AgentRegistry()
    registry.register(valid_role())
    assert registry.select({"planning"}) == ()
    assert len(registry.select({"planning"}, enabled_only=False)) == 1


def test_catalogue_rejects_boolean_version(tmp_path):
    path = tmp_path / "roles.json"
    path.write_text('{"version":true,"roles":[]}', encoding="utf-8")
    with pytest.raises(ValueError, match="unsupported catalogue version"):
        AgentRegistry.from_file(path)


@pytest.mark.parametrize(
    "document",
    [
        '{"version":1,"version":1,"roles":[]}',
        '{"version":1,"roles":[{"id":"planner","id":"other"}]}',
        '{"version":1,"roles":[],"extra":{"mode":"a","mode":"b"}}',
    ],
)
def test_catalogue_rejects_duplicate_keys(tmp_path, document):
    path = tmp_path / "roles.json"
    path.write_text(document, encoding="utf-8")
    with pytest.raises(ValueError, match="strict UTF-8 JSON"):
        AgentRegistry.from_file(path)


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_catalogue_rejects_nonstandard_json_constants(tmp_path, constant):
    path = tmp_path / "roles.json"
    path.write_text('{"version":1,"roles":[],"extra":' + constant + '}', encoding="utf-8")
    with pytest.raises(ValueError, match="strict UTF-8 JSON"):
        AgentRegistry.from_file(path)


def test_catalogue_rejects_malformed_json(tmp_path):
    path = tmp_path / "roles.json"
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(ValueError, match="strict UTF-8 JSON"):
        AgentRegistry.from_file(path)


def test_catalogue_rejects_invalid_utf8(tmp_path):
    path = tmp_path / "roles.json"
    path.write_bytes(bytes([255, 254]))
    with pytest.raises(ValueError, match="strict UTF-8 JSON"):
        AgentRegistry.from_file(path)


def test_catalogue_reports_missing_file_as_value_error(tmp_path):
    with pytest.raises(ValueError, match="cannot read catalogue"):
        AgentRegistry.from_file(tmp_path / "missing.json")


def test_catalogue_reports_directory_path_as_value_error(tmp_path):
    with pytest.raises(ValueError, match="cannot read catalogue"):
        AgentRegistry.from_file(tmp_path)
