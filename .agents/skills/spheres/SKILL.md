---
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

## Core CLI Workflow

1. Find work:

```bash
sp ready            # open issues with no open blocking dependencies
sp list             # all open issues
sp blocked          # open issues and what blocks them
```

2. Inspect before editing:

```bash
sp show <id>        # fields, dependencies, comments
```

3. Claim work:

```bash
sp update <id> --claim
```

4. Create durable follow-up work:

```bash
sp create "Short title" --type=story --parent=<epic-id> --description="why + what"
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
