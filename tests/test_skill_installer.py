from pathlib import Path

import pytest

from scripts.install_skills import SkillInstallError, install


def make_skill(root: Path, name: str = "demo-skill") -> Path:
    skill = root / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: A test skill.\n---\n\n# Demo\n",
        encoding="utf-8",
    )
    (skill / "references").mkdir()
    (skill / "references" / "guide.md").write_text("Reference\n", encoding="utf-8")
    return skill


def test_install_all_supported_platforms(tmp_path: Path) -> None:
    source = tmp_path / "source"
    project = tmp_path / "project"
    source.mkdir()
    project.mkdir()
    make_skill(source)

    result = install(source, project, ["codex", "claude", "cursor"])

    assert set(result) == {"codex", "claude", "cursor"}
    for relative in (
        ".agents/skills/demo-skill/SKILL.md",
        ".claude/skills/demo-skill/SKILL.md",
        ".cursor/skills/demo-skill/SKILL.md",
    ):
        assert (project / relative).is_file()
    assert (project / ".agents/skills/demo-skill/references/guide.md").is_file()


def test_existing_skill_is_preserved_without_overwrite(tmp_path: Path) -> None:
    source = tmp_path / "source"
    project = tmp_path / "project"
    source.mkdir()
    project.mkdir()
    make_skill(source)
    destination = project / ".agents/skills/demo-skill"
    destination.mkdir(parents=True)
    (destination / "SKILL.md").write_text("user-owned\n", encoding="utf-8")

    result = install(source, project, ["codex"])

    assert result["codex"]["demo-skill"] == "skipped-existing"
    assert (destination / "SKILL.md").read_text(encoding="utf-8") == "user-owned\n"


def test_overwrite_updates_files_without_deleting_extras(tmp_path: Path) -> None:
    source = tmp_path / "source"
    project = tmp_path / "project"
    source.mkdir()
    project.mkdir()
    make_skill(source)
    destination = project / ".agents/skills/demo-skill"
    destination.mkdir(parents=True)
    (destination / "local-note.md").write_text("keep\n", encoding="utf-8")

    result = install(source, project, ["codex"], overwrite=True)

    assert result["codex"]["demo-skill"] == "updated"
    assert (destination / "SKILL.md").is_file()
    assert (destination / "local-note.md").read_text(encoding="utf-8") == "keep\n"


def test_dry_run_does_not_write(tmp_path: Path) -> None:
    source = tmp_path / "source"
    project = tmp_path / "project"
    source.mkdir()
    project.mkdir()
    make_skill(source)

    result = install(source, project, ["codex"], dry_run=True)

    assert result["codex"]["demo-skill"] == "would-install"
    assert not (project / ".agents").exists()


def test_invalid_skill_name_is_rejected(tmp_path: Path) -> None:
    source = tmp_path / "source"
    project = tmp_path / "project"
    source.mkdir()
    project.mkdir()
    skill = make_skill(source, "demo-skill")
    (skill / "SKILL.md").write_text(
        "---\nname: another-name\ndescription: Invalid mismatch.\n---\n",
        encoding="utf-8",
    )

    with pytest.raises(SkillInstallError, match="must match"):
        install(source, project, ["codex"])


def test_missing_source_is_rejected(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()

    with pytest.raises(SkillInstallError, match="does not exist"):
        install(tmp_path / "missing", project, ["codex"])
