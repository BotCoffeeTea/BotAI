"""Regression tests for malformed and invalid state-store data."""

import pytest

from botai.state import StateStore


def test_state_store_rejects_malformed_json_with_clear_error(tmp_path) -> None:
    path = tmp_path / "state.json"
    path.write_text("{broken", encoding="utf-8")

    with pytest.raises(ValueError, match="not valid UTF-8 JSON"):
        StateStore(path).load()


def test_state_store_rejects_invalid_utf8(tmp_path) -> None:
    path = tmp_path / "state.json"
    path.write_bytes(bytes([255, 254]))

    with pytest.raises(ValueError, match="not valid UTF-8 JSON"):
        StateStore(path).load()


@pytest.mark.parametrize("invalid_state", [None, [], "invalid", 7])
def test_state_store_rejects_non_object_on_save(tmp_path, invalid_state) -> None:
    path = tmp_path / "state.json"

    with pytest.raises(ValueError, match="state must be a JSON object"):
        StateStore(path).save(invalid_state)

    assert not path.exists()
