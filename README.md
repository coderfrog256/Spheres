# Spheres (`sp`)

A simple local issue tracker for agents, built on a single SQLite database.
No git integration, no telemetry, no distributed sync — just issues, comments,
dependencies, and a ready queue.

```
○ sp-1 [epic] Auth  P1
○ sp-1-1 [story] Login form  P2  (coderfrog)
  blocked by: ○ sp-1-2 Sessions
```

## Install

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
```

This puts `sp` on your PATH (use the venv's bin, or activate it). Python ≥ 3.10,
stdlib only (no runtime dependencies).

## Quickstart

```bash
sp init                        # create .spheres.db + .agents/ (skill, memory) + AGENTS.md
sp create "Epic: Auth" --type=epic
sp create "Login form" --type=story --parent=sp-1 --description="why + what"
sp dep add sp-1-2 sp-1-1       # sp-1-2 is blocked by sp-1-1
sp ready                       # open issues with no open blocking deps
sp comment sp-1-1 "needs CSRF token"
sp close sp-1-1 sp-1-2
sp close sp-1-3 --comment "done as part of sp-1-1"   # closure reason
```

## Commands

| Command | Description |
|---|---|
| `sp init` | Initialize a workspace: `.spheres.db`, `.agents/skills/spheres/SKILL.md`, `.agents/memory/MEMORY.md`, `AGENTS.md` (merged, never stomped), `.gitignore` entry. Idempotent; no git side effects |
| `sp prime` | Condensed usage, ready issues, open/blocked counts, memory reminder |
| `sp create "Title" --type=epic\|story\|bug\|spike\|task [--parent <id>] [--priority 0-4] [--description ...] [--json]` | Create an issue (priority default 2). `--parent` must be an epic, **except tasks** which must be created under a story or bug (and can't be top-level). `--json` prints the created issue as JSON |
| `sp show <id> [--json]` | Fields, parent link, description, dependencies both directions, comments. `--json` includes parent, deps, and comments |
| `sp list [--type T] [--status open\|closed\|all] [--parent <id>] [--assigned\|--unassigned] [--json]` | Filtered listing (`--status all` shows open + closed; direct children only for `--parent`) |
| `sp ready [--json]` | Open issues whose `blocks` deps are all closed; priority then creation order |
| `sp blocked [--json]` | Open issues with open `blocks` deps, plus their blockers |
| `sp comment <id> "text"` | Append a comment |
| `sp dep add <id> <dep> [--precedes]` | `<id>` depends on `<dep>`; `blocks` (hard) by default, `precedes` is advisory. Rejects self-deps and cycles |
| `sp dep rm <id> <dep>` | Remove the dependency edge |
| `sp move <id> <parent> [--json]` | Reparent an existing issue (renames its id and its subtree, updating deps/comments). Parent must be an epic, or a story/bug for tasks |
| `sp update <id> [--title ...] [--description ...] [--priority N] [--assignee NAME] [--claim] [--unclaim]` | Edit fields; `--claim` assigns the current user (`$USER`) |
| `sp close <id> [id...] [--comment "reason"]` | Mark closed (multi-id); `--comment` adds a comment to each issue first (e.g. a closure reason) |

Errors go to stderr with exit code 1; output is plain text by default and
agent-parseable, or add `--json` on the read/create/move commands for
machine-readable output.
All commands resolve the workspace from the **current directory** — run `sp`
from the repository root.

## ID scheme

Sequential and nested: epics and other parent-less issues are `sp-1`, `sp-2`,
...; children are `sp-1-1`, `sp-1-2`, .... The parent is encoded in the id
(prefix), and `sp show` prints the parent link explicitly. By default
`--parent` must reference an existing epic; **tasks** must instead be nested
under a story or bug (no top-level tasks, no tasks under epics). Because the
parent is baked into the id, `sp move` changes a parent by re-minting the id
(and any descendants), updating dependencies and comments to follow.

## Status model

Issues are `open` or `closed`. "In progress" is an `assignee` (set with
`--claim`), not a status — claimed open issues still appear in `sp ready`.

## Dependencies

- `blocks` (default): `<id>` cannot be ready until `<dep>` is closed.
- `precedes`: advisory ordering hint; shown in `sp show`, never blocks.
- Validation at declaration: self-dependencies and circular `blocks` chains
  are rejected.

## Memory

There is no built-in memory system. `sp init` creates
`./.agents/memory/MEMORY.md`, which instructs agents to drop durable notes
(projects conventions, gotchas, decision rationale) as markdown files in that
folder. `sp prime` reminds agents the folder exists.

## Development

```bash
.venv/bin/pip install pytest
.venv/bin/pytest
```

Layout: `src/spheres/` (cli, db, ids, issues, deps, init_workspace),
`tests/`, `PLAN.md` for the full design.

## License

Spheres is released under the **GNU Affero General Public License v3.0
(AGPL-3.0)** — see the [`LICENSE`](./LICENSE) file for the full text.

In short: you may use, study, modify, and redistribute Spheres (including as a
network/remote service) provided that you share your modifications under the
same license and make source code available to users of any derived network
service.
