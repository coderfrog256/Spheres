"""Database access for Spheres: connection, schema, and query helpers."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone

DB_FILENAME = ".spheres.db"

# Bump when the schema changes in a way that requires migrating existing workspaces.
SCHEMA_VERSION = 2

# Single source of truth for the current `issues` table definition.
_ISSUES_DDL = """CREATE TABLE IF NOT EXISTS issues (
    id          TEXT PRIMARY KEY,
    type        TEXT NOT NULL CHECK (type IN ('epic', 'story', 'bug', 'spike', 'task')),
    title       TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    priority    INTEGER NOT NULL DEFAULT 2 CHECK (priority BETWEEN 0 AND 4),
    assignee    TEXT,
    created_at  TEXT NOT NULL,
    closed_at   TEXT
);"""

SCHEMA = _ISSUES_DDL + """

CREATE TABLE IF NOT EXISTS deps (
    from_id TEXT NOT NULL REFERENCES issues(id),
    to_id   TEXT NOT NULL REFERENCES issues(id),
    kind    TEXT NOT NULL CHECK (kind IN ('blocks', 'precedes')),
    PRIMARY KEY (from_id, to_id, kind)
);

CREATE TABLE IF NOT EXISTS comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    issue_id   TEXT NOT NULL REFERENCES issues(id),
    body       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def db_path(root: str = ".") -> str:
    """Path to the Spheres database for the given project root."""
    return os.path.join(root, DB_FILENAME)


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _migrate_add_task_type(conn: sqlite3.Connection) -> None:
    """v1 -> v2: widen the `issues.type` CHECK to include 'task'.

    SQLite cannot ALTER a CHECK constraint, so the issues table is rebuilt in
    place. Foreign keys are disabled around the rebuild so the child rows in
    deps/comments survive the DROP without cascading.
    """
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.executescript(
            """
            BEGIN;
            CREATE TABLE issues_new (
                id          TEXT PRIMARY KEY,
                type        TEXT NOT NULL CHECK (type IN ('epic', 'story', 'bug', 'spike', 'task')),
                title       TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
                priority    INTEGER NOT NULL DEFAULT 2 CHECK (priority BETWEEN 0 AND 4),
                assignee    TEXT,
                created_at  TEXT NOT NULL,
                closed_at   TEXT
            );
            INSERT INTO issues_new (id, type, title, description, status, priority, assignee, created_at, closed_at)
                SELECT id, type, title, description, status, priority, assignee, created_at, closed_at FROM issues;
            DROP TABLE issues;
            ALTER TABLE issues_new RENAME TO issues;
            COMMIT;
            """
        )
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


# Migrations keyed by the target schema version they bring a database up to.
MIGRATIONS = {
    2: _migrate_add_task_type,
}


def _run_migrations(conn: sqlite3.Connection) -> None:
    """Bring an existing database up to SCHEMA_VERSION, tracking progress in user_version."""
    current = conn.execute("PRAGMA user_version").fetchone()[0]
    for version in range(1, SCHEMA_VERSION + 1):
        if version <= current:
            continue
        migration = MIGRATIONS.get(version)
        if migration is not None:
            migration(conn)
        conn.execute(f"PRAGMA user_version = {int(version)}")
    conn.commit()


def open_db(path: str, create: bool = False) -> sqlite3.Connection:
    """Open the database. If it does not exist and create is set, create it with the schema."""
    if not create and not os.path.exists(path):
        raise WorkspaceNotFound(path)
    existed = os.path.exists(path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if not existed:
        conn.executescript(SCHEMA)
        conn.execute(f"PRAGMA user_version = {int(SCHEMA_VERSION)}")
    else:
        conn.executescript(SCHEMA)
        _run_migrations(conn)
    conn.commit()
    return conn


def init_db(path: str) -> bool:
    """Create the database file and schema. Returns True if created, False if it already existed."""
    if os.path.exists(path):
        return False
    conn = open_db(path, create=True)
    try:
        conn.commit()
    finally:
        conn.close()
    return True


class WorkspaceNotFound(RuntimeError):
    """Raised when a command is run in a directory without a Spheres database."""

    def __init__(self, path: str):
        super().__init__(f"no Spheres workspace found (missing {path}); run 'sp init' first")
        self.path = path


def require_db(root: str = ".") -> sqlite3.Connection:
    """Open the workspace database, raising WorkspaceNotFound if absent."""
    return open_db(db_path(root), create=False)
