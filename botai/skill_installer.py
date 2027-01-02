"""Install repository skills into supported AI project directories.

This installer only copies reviewed SKILL.md packages. It does not execute skill
instructions, install software, access credentials, or modify AI account settings.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

PLATFORM_DIRS = {
    "codex": [Path(".agents/skills")],
    "claude": [Path(".claude/skills")],
    "cursor": [Path(".cursor/skills")],
    "copilot": [Path(".github/skills")],
    "gemini": [Path(".gemini/skills")],
    "opencode": [Path(".opencode/skills")],
}
FRONTMATTER = re.compile(r"\A---\s*\n(?P<meta>.*?)\n---\s*(?:\n|$)", re.DOTALL)


class SkillInstallError(ValueError):
    """Raised when a skill package is unsafe or invalid."""


def discover_skills(source: Path) -> list[Path]:
    source = source.resolve()
    if not source.is_dir():
        raise SkillInstallError(f"Skill source directory does not exist: {source}")
    skills = []
    for candidate in sorted(source.iterdir()):
        if candidate.is_symlink() or not candidate.is_dir():
            continue
        skill_file = candidate / "SKILL.md"
        if skill_file.is_file() and not skill_file.is_symlink():
            validate_skill(skill_file)
            skills.append(candidate)
    if not skills:
        raise SkillInstallError(f"No valid skill packages found in {source}")
    return skills


def validate_skill(skill_file: Path) -> None:
    text = skill_file.read_text(encoding="utf-8")
    match = FRONTMATTER.match(text)
    if not match:
        raise SkillInstallError(f"Missing YAML frontmatter: {skill_file}")
    metadata = match.group("meta")
    name = re.search(r"(?m)^name:\s*([a-z0-9][a-z0-9-]*)\s*$", metadata)
    description = re.search(r"(?m)^description:\s*.+$", metadata)
    if not name or not description:
        raise SkillInstallError(
            f"Skill frontmatter requires a valid name and non-empty description: {skill_file}"
        )
    if name.group(1) != skill_file.parent.name:
        raise SkillInstallError(
            f"Skill directory '{skill_file.parent.name}' must match frontmatter name "
            f"'{name.group(1)}'"
        )


def copy_skill(source: Path, destination: Path, *, overwrite: bool, dry_run: bool) -> str:
    if destination.exists() and not destination.is_dir():
        raise SkillInstallError(f"Destination exists and is not a directory: {destination}")
    if destination.is_symlink():
        raise SkillInstallError(f"Refusing symlink destination: {destination}")
    for parent in destination.parents:
        if parent.is_symlink():
            raise SkillInstallError(f"Refusing symlink parent directory: {parent}")
    if destination.exists() and not overwrite:
        return "skipped-existing"

    existed = destination.exists()
    for item in source.rglob("*"):
        if item.is_symlink():
            raise SkillInstallError(f"Refusing symlink in skill package: {item}")
        if not item.is_file() and not item.is_dir():
            raise SkillInstallError(f"Unsupported filesystem entry: {item}")
    if not dry_run:
        destination.mkdir(parents=True, exist_ok=True)
        for item in source.rglob("*"):
            relative = item.relative_to(source)
            target = destination / relative
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, target)
    return "updated" if existed else ("would-install" if dry_run else "installed")


def install(
    source: Path,
    project: Path,
    platforms: list[str],
    *,
    overwrite: bool = False,
    dry_run: bool = False,
) -> dict[str, dict[str, str]]:
    project = project.resolve()
    if not project.is_dir():
        raise SkillInstallError(f"Project directory does not exist: {project}")
    skills = discover_skills(source)
    results: dict[str, dict[str, str]] = {}
    for platform in platforms:
        for target_root_relative in PLATFORM_DIRS[platform]:
            target_root = project / target_root_relative
            for skill in skills:
                key = str(target_root_relative / skill.name)
                results.setdefault(platform, {})[key] = copy_skill(
                    skill, target_root / skill.name, overwrite=overwrite, dry_run=dry_run
                )
    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("skills"))
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument(
        "--platform", choices=["all", *PLATFORM_DIRS], default="all",
        help="Target AI environment(s); all writes to each supported project skill directory.",
    )
    parser.add_argument("--overwrite", action="store_true",
                        help="Update matching files without deleting extra destination files.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate and report without writing files.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    platforms = list(PLATFORM_DIRS) if args.platform == "all" else [args.platform]
    try:
        results = install(
            args.source, args.project, platforms,
            overwrite=args.overwrite, dry_run=args.dry_run,
        )
    except (OSError, SkillInstallError) as exc:
        print(f"skill installation failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "project": str(args.project.resolve()),
        "dry_run": args.dry_run,
        "results": results,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
