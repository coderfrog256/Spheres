# Changelog

All notable changes to Spheres are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-11-29

### Added
- **`task` issue type**: fine-grained steps that must be nested under a `story`
  or `bug`. Top-level tasks and tasks under an `epic` are rejected with an
  explicit `a task requires a parent story or bug` error.
- **`sp move <id> <parent>`**: reparent an existing issue. Because the parent is
  encoded in the id prefix, this re-mints the issue's id and every descendant's,
  rewriting `deps` and `comments` to follow, with an id-collision guard.
- **`--json` output** on `create`, `show`, `list`, `ready`, `blocked`, and `move`
  for machine-readable, audit-friendly output. `show --json` includes the parent,
  both dependency directions, and comments.
- **Schema versioning** via `PRAGMA user_version`, with a `v1 -> v2` migration that
  rebuilds the `issues` table to widen the `type` CHECK constraint while preserving
  `deps`/`comments` on existing workspaces.
- Durable memory note on schema versioning (`.agents/memory/schema-versioning.md`)
  and a migration test suite (`tests/test_migration.py`).

### Changed
- **`sp show`** now prints the parent link for child issues
  (`parent: sp-X [type] title`), derived from the id and verified against the DB.
- Error messages use correct articles (e.g. `an epic`, not `a epic`).

### Fixed
- Reparenting (and schema migration) now disable foreign-key enforcement around id
  rewrites so references don't trip the `FOREIGN KEY` constraint mid-rename.

## [0.1.0]

### Added
- Initial release: `sp`, a local single-file SQLite issue tracker for agents.
- Workspace commands: `sp init` (idempotent, merge-safe `AGENTS.md`, skill, and
  memory artifacts) and `sp prime` (usage, ready issues, open/blocked counts).
- Issue commands: `create`, `show`, `list`, `ready`, `blocked`, `comment`,
  `update` (incl. `--claim`/`--unclaim`), and `close` (multi-id, `--comment` for a
  closure reason).
- Issue types `epic`, `story`, `bug`, and `spike`, with a nested ID scheme
  (`sp-1`, `sp-1-1`, ...).
- Dependencies: `sp dep add/rm` with `blocks` (hard) and `precedes` (advisory)
  kinds, self-dependency and circular-block rejection, and ready/blocked
  computation.
- `pytest` suite, `README`, and AGPL-3.0 license.

## Version history

- [`Unreleased`](#unreleased)
- [`0.2.0`](#020---2026-11-29)
- [`0.1.0`](#010)
