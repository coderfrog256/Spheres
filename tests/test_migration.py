"""Tests for schema migration of existing (pre-task-type) Spheres databases."""

import sqlite3

import pytest

from spheres.db import SCHEMA_VERSION, db_path, open_db

# The original v1 issues table: a 4-type CHECK and no 'task'.
LEGACY_SCHEMA = """
CREATE TABLE issues (
    id          TEXT PRIMARY KEY,
    type        TEXT NOT NULL CHECK (type IN ('epic', 'story', 'bug', 'spike')),
    title       TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    priority    INTEGER NOT NULL DEFAULT 2 CHECK (priority BETWEEN 0 AND 4),
    assignee    TEXT,
    created_at  TEXT NOT NULL,
    closed_at   TEXT
);
CREATE TABLE deps (
    from_id TEXT NOT NULL REFERENCES issues(id),
    to_id   TEXT NOT NULL REFERENCES issues(id),
    kind    TEXT NOT NULL CHECK (kind IN ('blocks', 'precedes')),
    PRIMARY KEY (from_id, to_id, kind)
);
CREATE TABLE comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    issue_id   TEXT NOT NULL REFERENCES issues(id),
    body       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


@pytest.fixture
def legacy_workspace(tmp_path, monkeypatch):
    """A chdir'd temp dir containing a legacy v1 .spheres.db with some data."""
    monkeypatch.chdir(tmp_path)
    path = str(tmp_path / ".spheres.db")
    c = sqlite3.connect(path)
    c.executescript(LEGACY_SCHEMA)
    c.execute(
        "INSERT INTO issues VALUES ('sp-1','epic','Epic','','open',2,NULL,'2026-01-01T00:00:00Z',NULL)"
    )
    c.execute(
        "INSERT INTO issues VALUES ('sp-1-1','story','Story','','open',2,NULL,'2026-01-01T00:00:00Z',NULL)"
    )
    c.execute("INSERT INTO deps VALUES ('sp-1-1','sp-1','blocks')")
    c.execute("INSERT INTO comments VALUES (1,'sp-1-1','hello','2026-01-01T00:00:00Z')")
    c.commit()
    c.close()
    return tmp_path


def test_fresh_db_has_current_schema_version(workspace):
    conn = open_db(str(db_path(".")), create=False)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    finally:
        conn.close()


def test_legacy_db_migrates_to_current(legacy_workspace):
    conn = open_db(str(db_path(".")), create=False)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        # Existing rows and child references survive the rebuild.
        assert conn.execute("SELECT COUNT(*) FROM issues").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM deps").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM comments").fetchone()[0] == 1
        assert conn.execute("SELECT title FROM issues WHERE id='sp-1-1'").fetchone()[0] == "Story"
        # The widened CHECK now admits 'task'.
        conn.execute("INSERT INTO issues (id, type, title, status, priority, created_at) "
                     "VALUES ('sp-1-1-1','task','T','open',2,'2026-01-01T00:00:00Z')")
        conn.commit()
        assert conn.execute("SELECT COUNT(*) FROM issues WHERE type='task'").fetchone()[0] == 1
    finally:
        conn.close()


def test_migration_is_idempotent(legacy_workspace):
    # Opening twice must not corrupt data or re-migrate.
    for _ in range(2):
        conn = open_db(str(db_path(".")), create=False)
        assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        assert conn.execute("SELECT COUNT(*) FROM issues").fetchone()[0] == 2
        conn.close()
