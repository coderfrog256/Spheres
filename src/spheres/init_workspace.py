"""Workspace initialization artifacts and the `sp init` implementation."""

from __future__ import annotations

import os

from .db import db_path, init_db

AGENTS_BEGIN = "<!-- sp:begin -->"
AGENTS_END = "<!-- sp:end -->"

AGENTS_RULES = f"""{AGENTS_BEGIN}
### Spheres Rules

- Use `sp` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `sp prime` for detailed command reference, ready work, and session recovery
- If you encounter a bug or something that can be improved which is not directly related to your current changes, feel free to file a bug or add a story using `sp`.
- Durable notes: read and write markdown files in `.agents/memory/` (see `MEMORY.md` there)
{AGENTS_END}"""

MEMORY_MD = """# Memory

This folder is the project's durable memory. If you find information, context,
or agent behaviors that may be useful to refer to in the future (project
conventions, gotchas, decisions and their rationale), create a markdown file
here.

- One file per topic, kebab-case names (e.g. `testing-conventions.md`).
- Keep entries short and current: update an existing file rather than duplicating.
- This is project memory, not task tracking — use `sp` for issues and dependencies.
"""

SKILL_MD = """---
name: spheres
description: Use when working in a repository that uses sp or Spheres for durable project task tracking, issue dependencies, and blocker management. Trigger when the user asks to find ready work, create or close tasks, inspect dependencies, or recover project context.
---

# Spheres

Use Spheres as the shared project task system. Local plans and scratch files are
useful, but they are not the durable source of truth for project work.

## First Step

Run from the repository root (Spheres resolves its workspace from the
current directory):

```bash
sp prime
```

If that fails with "no Spheres workspace", check that `.spheres.db` exists at
the repo root (run `sp init` if the project has not been initialized).

Issue types: `epic`, `story`, `bug`, `spike`, and `task`. Tasks are fine-grained
steps that MUST be nested under a story or bug (no top-level tasks, no tasks
under epics). Parent defaults: everything else nests under an epic. Add `--json`
to `create`, `show`, `list`, `ready`, `blocked`, or `move` for machine-readable output.

## Core CLI Workflow

1. Find work:

```bash
sp ready            # open issues with no open blocking dependencies
sp list             # all open issues
sp blocked          # open issues and what blocks them
```

2. Inspect before editing:

```bash
sp show <id>        # fields, parent link, dependencies, comments
```

3. Claim work:

```bash
sp update <id> --claim
```

4. Create durable follow-up work:

```bash
sp create "Short title" --type=story --parent=<epic-id> --description="why + what"
sp create "A step" --type=task --parent=<story-or-bug-id>   # tasks nest under a story/bug
sp move <id> <parent>    # reparent an existing issue (re-mints its id)
sp dep add <id> <dep-id>            # <id> is blocked by <dep-id>
sp dep add <id> <dep-id> --precedes  # advisory ordering only
```

5. Comment and close:

```bash
sp comment <id> "what happened and why"
sp close <id> [id...]
sp close <id> --comment "why it's closed"   # adds a comment first (closure reason)
```

## Memory

Read and write markdown files in `.agents/memory/` for durable project facts
(see `MEMORY.md` there).
"""


def _write_if_missing(path: str, content: str) -> str:
    """Write content to path if the file does not exist. Returns 'created' or 'skipped'."""
    if os.path.exists(path):
        return "skipped"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return "created"


def _agents_md_update(path: str) -> str:
    """Create or merge AGENTS.md with the Spheres rules block. Returns an action label."""
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(AGENTS_RULES + "\n")
        return "created"
    with open(path, "r", encoding="utf-8") as f:
        existing = f.read()
    if AGENTS_BEGIN in existing:
        return "up-to-date"
    with open(path, "a", encoding="utf-8") as f:
        f.write("\n" + AGENTS_RULES + "\n")
    return "merged"


def _gitignore_update(path: str, entry: str) -> str:
    if not os.path.exists(path):
        return "absent"
    with open(path, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()
    if any(entry in line or "*.db" in line for line in lines):
        return "up-to-date"
    with open(path, "a", encoding="utf-8") as f:
        f.write(entry + "\n")
    return "merged"


def init_workspace(root: str = ".") -> list[tuple[str, str]]:
    """Initialize a Spheres workspace. Returns [(relative path, action), ...] in order."""
    results: list[tuple[str, str]] = []

    db_created = init_db(db_path(root))
    results.append((".spheres.db", "created" if db_created else "exists"))

    results.append(
        (".agents/skills/spheres/SKILL.md", _write_if_missing(os.path.join(root, ".agents/skills/spheres/SKILL.md"), SKILL_MD))
    )
    results.append(
        (".agents/memory/MEMORY.md", _write_if_missing(os.path.join(root, ".agents/memory/MEMORY.md"), MEMORY_MD))
    )
    results.append((".gitignore", _gitignore_update(os.path.join(root, ".gitignore"), ".spheres.db")))
    results.append(("AGENTS.md", _agents_md_update(os.path.join(root, "AGENTS.md"))))
    return results
