# Auto Skill Installer

## Purpose

BotAI stores reusable agent instructions under skills/<skill-name>/. The installer copies these packages into a target coding-agent project so the target agent can discover and invoke them.

The installer is a local, standard-library Python utility. It does not call an AI provider, access GitHub credentials, execute imported scripts, change account settings, or install global skills.

## Supported project targets

| Target | Project skill directory |
|---|---|
| OpenAI Codex | .agents/skills/ |
| Claude Code | .claude/skills/ |
| Cursor | .cursor/skills/ |
| GitHub Copilot | .github/skills/ |
| Gemini CLI | .gemini/skills/ |
| OpenCode | .opencode/skills/ |

The all option writes one copy to each listed target directory. Vendor support and discovery behavior can change; verify the target agent's current documentation when adding another environment.

This is support for local coding-agent project folders, not universal installation into every AI chat product. ChatGPT web/mobile and hosted chat products may require their own skill upload, workspace distribution, or administrative flow. The script cannot access those account-level interfaces.

## Requirements

- Python 3.12 or later.
- The BotAI repository checked out locally.
- A writable local target project directory.
- No third-party Python packages.

## Install

Run from the BotAI repository root.

Preview the changes first:

```bash
python scripts/install_skills.py --project /absolute/path/to/target-project --platform all --dry-run
```

Install into all supported project locations:

```bash
python scripts/install_skills.py --project /absolute/path/to/target-project --platform all
```

Install for one environment:

```bash
python scripts/install_skills.py --project /absolute/path/to/target-project --platform codex
python scripts/install_skills.py --project /absolute/path/to/target-project --platform claude
python scripts/install_skills.py --project /absolute/path/to/target-project --platform cursor
```

Other platform selectors are copilot, gemini, and opencode.

## Update behavior and safety

- A destination skill that already exists is skipped by default. This protects locally customized skill content.
- --overwrite updates files that also exist in the source package. It does not delete extra destination files.
- --dry-run validates packages and reports planned outcomes without writing files.
- The installer validates SKILL.md frontmatter fields name and description, and requires the metadata name to match the folder name.
- Symbolic links in skill packages and symbolic-link destinations are rejected.
- The installer does not execute scripts contained in skills.
- The target path must already exist. The tool does not guess the user's project directory or install into home/system directories.

Example update:

```bash
python scripts/install_skills.py --project /absolute/path/to/target-project --platform all --dry-run
python scripts/install_skills.py --project /absolute/path/to/target-project --platform all --overwrite
```

## After installation

1. Inspect the JSON report and confirm each expected skill was installed or intentionally skipped.
2. Open the target project in the intended AI coding environment.
3. Ask the agent to list or inspect the installed skills and invoke botai-implementation or the task-specific skill explicitly.
4. Restart or reload the coding environment if it does not discover new skills automatically.
5. For ChatGPT desktop or hosted ChatGPT workspaces, use the product's supported skill import/distribution interface rather than assuming local project files activate account-level skills.

## Extending platform support

Add a platform key and one or more project-relative skill directories to PLATFORM_DIRS in scripts/install_skills.py. Add tests for the new mapping and document the vendor's supported discovery path. Do not add global paths or silently infer a home directory.
