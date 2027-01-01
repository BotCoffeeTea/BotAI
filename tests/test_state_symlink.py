"""Regression tests for StateStore symlink handling."""

import os

import pytest

from botai.state import StateStore


@pytest.mark.skipif(os.name == "nt", reason="symlink creation may require Windows privileges")
def test_save_through_symlink_updates_target_without_replacing_alias(tmp_path) -> None:
    target = tmp_path / "state.json"
    alias = tmp_path / "alias.json"
    target.write_text('{"revision": 1}\n', encoding="utf-8")
    alias.symlink_to(target)

    store = StateStore(alias)
    store.save({"revision": 2})

    assert alias.is_symlink()
    assert target.read_text(encoding="utf-8") == '{\n  "revision": 2\n}\n'
    assert StateStore(alias).load() == {"revision": 2}
