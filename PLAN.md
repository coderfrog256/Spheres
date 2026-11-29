# Spheres — Plan

A simple Python issue tracker to replace Beads (`bd`) with `sp`.
Single local SQLite database, no git integration, no telemetry, no distributed
sync, no memory system. The durable-memory role is taken by a plain
`./.agents/memory/` folder that `sp init` sets up.

## Goals

- Issue types: `epic`, `story`, `bug`, `spike`
- Comments on issues
- Two dependency edge kinds: `blocks` (hard dependency) and `precedes` (ordering hint)
- `sp ready` lists open issues with no open `blocks` dependencies
- Validation at declaration time: no self-deps, no circular `blocks` chains
- Agent-friendly: `sp init` plants the skill + AGENTS.md + memory folder;
  `sp prime` prints usage + open tickets + a memory reminder

## Non-goals

- Priority beyond a simple 0–4 integer
- Search, stats, doctor/lint, defer/supersede/stale/orphans, formulas,
  assignee-guarded updates, notes/acceptance-criteria sections
- Git hooks/commit integration, remote sync, credentials, Dolt
- Any kind of built-in "memory" feature beyond the memory folder

## CLI (v1)

| Command | Description |
|---|---|
| `sp init` | Create `.agents/` (skill, memory), root `AGENTS.md`, empty `.spheres.db` |
| `sp prime` | Usage summary, ready/open tickets, reminder about `.agents/memory/` |
| `sp create "Title" --type=epic\|story\|bug\|spike [--parent <id>] [--priority 0-4] [--description ...]` | Create an issue (priority default 2) |
| `sp show <id>` | Full detail: fields, deps both directions, comments |
| `sp list [--type T] [--status open\|closed] [--parent <id>] [--assigned \| --unassigned]` | Filtered listing |
| `sp ready` | Open issues whose `blocks` deps are all closed; ordered by priority then creation |
| `sp blocked` | Open issues with at least one open `blocks` dep, showing what blocks them |
| `sp comment <id> "text"` | Append a comment |
| `sp dep add <id> <dep-id> [--precedes]` | `<id>` depends on `<dep-id>`; default kind `blocks`. Validates self/circular |
| `sp dep rm <id> <dep-id>` | Remove a dependency edge |
| `sp update <id> [--title ...] [--description ...] [--priority N] [--assignee NAME] [--claim] [--unclaim]` | Edit fields; `--claim` = assign to current user, `--unclaim` clears |
| `sp close <id> [id...]` | Mark closed (multi-id supported) |

Exit codes: 0 success, non-zero with a one-line error message on stderr.

## Status model

Issues are `open` or `closed`. "In progress" is expressed with an `assignee`
column set via `--claim` (defaults to `$USER`). Claiming never changes status,
and `sp ready` includes claimed open issues (claiming is not exclusive).

## ID scheme

Sequential, nested under epics:

- Epics / parent-less issues: `sp-1`, `sp-2`, ...
- Children of an epic: `sp-1-1`, `sp-1-2`, ...
- Deeper nesting allowed: `sp-1-1-2`

`--parent` requires an existing **epic**. Child sequences are derived from the
max existing sibling sequence + 1 (no deletions exist, so this is safe).

## Database: `.spheres.db` (repo root, gitignored)

```sql
issues(
  id          TEXT PRIMARY KEY,          -- sp-1, sp-1-2, ...
  type        TEXT NOT NULL CHECK (type IN ('epic','story','bug','spike')),
  title       TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','closed')),
  priority    INTEGER NOT NULL DEFAULT 2 CHECK (priority BETWEEN 0 AND 4),
  assignee    TEXT,                      -- NULL = unassigned
  created_at  TEXT NOT NULL,             -- ISO 8601 UTC
  closed_at   TEXT
);

deps(
  from_id TEXT NOT NULL REFERENCES issues(id),  -- depends on
  to_id   TEXT NOT NULL REFERENCES issues(id),  -- is depended upon
  kind    TEXT NOT NULL CHECK (kind IN ('blocks','precedes')),
  PRIMARY KEY (from_id, to_id, kind)
);

comments(
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  issue_id   TEXT NOT NULL REFERENCES issues(id),
  body       TEXT NOT NULL,
  created_at TEXT NOT NULL
);
```

## Validation

- `dep add`: reject self-dependency; reject if adding a `blocks` edge would
  create a cycle (DFS over `blocks` edges only); reject unknown issue IDs;
  duplicate edges are an idempotent no-op.
- `create --parent`: parent must exist and be type `epic`.
- `close`/`show`/etc.: unknown IDs → clear error, non-zero exit.
- `sp ready`: an issue is ready iff `status='open'` and every `blocks` dep's
  target is closed. `precedes` edges are shown in `show`/`list` output as
  advisory hints but never block.

## `sp init` artifacts

- `.spheres.db` — created with the schema (fails with a hint if it already
  exists without `--force`)
- `.agents/skills/spheres/SKILL.md` — skill for agent discovery
- `.agents/memory/MEMORY.md` — instructs the agent that it may create
  markdown files in this folder for durable facts/behaviors worth revisiting
- `AGENTS.md` (repo root) — rules: use `sp` for all task tracking (no
  TodoWrite/markdown TODO lists), run `sp prime` for the command reference,
  feel free to file bugs/stories for off-task findings
- Appends `.spheres.db` to `.gitignore` if that file exists and the entry is
  not already present

`sp init` does **not** touch git (no repo init, no hooks). It must be safe to
re-run in an existing project: each artifact is created only if missing,
and text files that already exist are merged, never stomped:

- `AGENTS.md` exists → append the Spheres rules inside a clearly marked
  block (`<!-- sp:begin -->` ... `<!-- sp:end -->`), skipping the append if
  the markers are already present (idempotent).
- `AGENTS.md` missing → created with the Spheres rules (still wrapped in
  markers so a later re-init merges cleanly).
- `SKILL.md` / `MEMORY.md` exist → left untouched, reported as skipped.
- The DB must not be re-initialized on top of an existing one (reported as
  skipped; `--force` is not needed for v1).

## `sp prime` output

1. Short usage block (the command table above, condensed)
2. `sp ready` list (top open, unblocked issues with id + title)
3. Count of all open issues + count of blocked
4. Reminder: "Durable notes: read/write `.agents/memory/` (see MEMORY.md)"

## Package layout

```
pyproject.toml            # setuptools or hatchling; console script: sp = spheres.cli:main
src/spheres/
  __init__.py
  cli.py                  # argparse dispatch + subcommand handlers
  db.py                   # connection, schema, migrations, query helpers
  ids.py                  # ID generation (sp-N, sp-N-M)
  deps.py                 # dependency ops + cycle detection
  render.py               # text output formatting for list/show/prime
tests/
  test_ids.py
  test_deps.py            # circularity, self-dep, ready/blocked computation
  test_cli.py             # init/create/comment/close end-to-end via subprocess or CliRunner
```

Stdlib only (`argparse`, `sqlite3`, `datetime`). Python ≥ 3.10.
Development: local venv (`.venv`), `pip install -e .` so `sp` is on PATH.

## Build order (tracked in the bd tracker as epics/stories)

1. **E1 Scaffolding** — package skeleton, pyproject, entry point, `sp --help`
2. **E2 Data layer + init** — schema, `sp init` (DB + artifacts)
3. **E3 Issue commands** — create/show/list/comment/update/close, ID scheme
4. **E4 Dependencies** — dep add/rm, cycle validation, ready, blocked, prime
5. **E5 Polish & tests** — test suite, edge cases, README

E2→E3→E4 form a dependency chain; E5 depends on E3+E4.
