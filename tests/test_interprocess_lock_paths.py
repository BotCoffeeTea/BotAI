"""Tests for canonical cross-process lock paths."""

import os

import pytest

from botai.interprocess_lock import interprocess_lock


@pytest.mark.skipif(os.name == "nt", reason="symlink creation may require Windows privileges")
def test_symlink_alias_uses_target_lock_file(tmp_path) -> None:
    target = tmp_path / "state.json"
    alias = tmp_path / "alias.json"
    target.write_text("{}", encoding="utf-8")
    alias.symlink_to(target)

    with interprocess_lock(alias):
        assert (tmp_path / ".state.json.lock").is_file()
        assert not (tmp_path / ".alias.json.lock").exists()


def test_relative_and_absolute_paths_use_same_lock_file(tmp_path, monkeypatch) -> None:
    target = tmp_path / "state.json"
    target.write_text("{}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    with interprocess_lock("state.json"):
        assert (tmp_path / ".state.json.lock").is_file()

    with interprocess_lock(target):
        assert (tmp_path / ".state.json.lock").is_file()
