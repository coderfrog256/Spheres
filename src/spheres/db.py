"""Database access for Spheres: connection, schema, and query helpers."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone

DB_FILENAME = ".spheres.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS issues (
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


def open_db(path: str, create: bool = False) -> sqlite3.Connection:
    """Open the database. If it does not exist and create is set, create it with the schema."""
    if not create and not os.path.exists(path):
        raise WorkspaceNotFound(path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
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
