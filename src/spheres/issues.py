"""Issue CRUD queries for Spheres."""

from __future__ import annotations

import re
import sqlite3

from .db import now_iso
from .ids import next_issue_id

VALID_TYPES = ("epic", "story", "bug", "spike")


def create_issue(
    conn: sqlite3.Connection,
    type_: str,
    title: str,
    parent_id: str | None = None,
    priority: int = 2,
    description: str = "",
) -> sqlite3.Row:
    if type_ not in VALID_TYPES:
        raise ValueError(f"invalid type: {type_} (expected one of {', '.join(VALID_TYPES)})")
    if not (0 <= priority <= 4):
        raise ValueError("priority must be 0-4")
    issue_id = next_issue_id(conn, parent_id)
    now = now_iso()
    conn.execute(
        "INSERT INTO issues (id, type, title, description, status, priority, created_at) "
        "VALUES (?, ?, ?, ?, 'open', ?, ?)",
        (issue_id, type_, title, description, priority, now),
    )
    conn.commit()
    return get_issue(conn, issue_id)


def get_issue(conn: sqlite3.Connection, issue_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM issues WHERE id = ?", (issue_id,)).fetchone()


def list_issues(
    conn: sqlite3.Connection,
    type_: str | None = None,
    status: str = "open",
    parent: str | None = None,
    assigned: bool | None = None,
) -> list[sqlite3.Row]:
    query = "SELECT * FROM issues WHERE 1=1"
    params: list[object] = []
    if type_:
        query += " AND type = ?"
        params.append(type_)
    query += " AND status = ?"
    params.append(status)
    if assigned is True:
        query += " AND assignee IS NOT NULL"
    elif assigned is False:
        query += " AND assignee IS NULL"
    query += " ORDER BY id"
    rows = conn.execute(query, params).fetchall()
    if parent:
        # Direct children only: the parent ID followed by exactly one numeric segment.
        child_re = re.compile(re.escape(parent) + r"-\d+$")
        rows = [r for r in rows if child_re.fullmatch(r["id"])]
    return rows


def add_comment(conn: sqlite3.Connection, issue_id: str, body: str) -> sqlite3.Row:
    if get_issue(conn, issue_id) is None:
        raise KeyError(issue_id)
    cur = conn.execute(
        "INSERT INTO comments (issue_id, body, created_at) VALUES (?, ?, ?)",
        (issue_id, body, now_iso()),
    )
    conn.commit()
    return conn.execute("SELECT * FROM comments WHERE id = ?", (cur.lastrowid,)).fetchone()


def update_issue(conn: sqlite3.Connection, issue_id: str, fields: dict) -> sqlite3.Row:
    """Update the given fields (title, description, priority, assignee).
    assignee=None clears the assignee."""
    if get_issue(conn, issue_id) is None:
        raise KeyError(issue_id)
    sets = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE issues SET {sets} WHERE id = ?", (*fields.values(), issue_id))
    conn.commit()
    return get_issue(conn, issue_id)


def close_issues(conn: sqlite3.Connection, issue_ids: list[str]) -> list[sqlite3.Row]:
    closed = []
    now = now_iso()
    for issue_id in issue_ids:
        row = get_issue(conn, issue_id)
        if row is None:
            raise KeyError(issue_id)
        conn.execute("UPDATE issues SET status = 'closed', closed_at = ? WHERE id = ?", (now, issue_id))
        closed.append(row)
    conn.commit()
    return [get_issue(conn, i) for i in issue_ids]
