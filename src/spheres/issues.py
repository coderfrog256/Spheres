"""Issue CRUD queries for Spheres."""

from __future__ import annotations

import re
import sqlite3

from .db import now_iso
from .ids import next_issue_id, parent_of, require_parent_for

VALID_TYPES = ("epic", "story", "bug", "spike", "task")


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
    require_parent_for(type_, parent_id)
    issue_id = next_issue_id(conn, parent_id, type_)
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
    if status != "all":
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


def reparent_issue(
    conn: sqlite3.Connection, issue_id: str, new_parent_id: str
) -> tuple[sqlite3.Row, list[tuple[str, str]]]:
    """Move an issue (and its whole subtree) under a new parent by renaming ids.

    Because parent ids are encoded as a prefix in child ids, changing a parent
    requires new ids. Every id in the subtree that starts with issue_id (on a
    segment boundary) is rewritten with the new base id. Dependencies and
    comments are updated to follow. Returns (the issue's new row, list of
    (old_id, new_id) renames).
    """
    row = get_issue(conn, issue_id)
    if row is None:
        raise KeyError(issue_id)
    from .ids import ParentError, _validate_parent

    _validate_parent(conn, new_parent_id, row["type"])
    if parent_of(issue_id) == new_parent_id:
        return row, []

    new_base = next_issue_id(conn, new_parent_id, row["type"])

    # All ids in the subtree: issue_id itself plus any sp-...-<numeric> tail.
    subtree_re = re.compile(re.escape(issue_id) + r"(-\d+)*$")
    renames: list[tuple[str, str]] = []
    for (oid,) in conn.execute("SELECT id FROM issues"):
        if subtree_re.fullmatch(oid):
            renames.append((oid, new_base + oid[len(issue_id):]))

    # Guard against a rename landing on an id that exists but is not in this subtree.
    moved_ids = {old for old, _ in renames}
    new_ids = {new for _, new in renames}
    all_ids = {r[0] for r in conn.execute("SELECT id FROM issues")}
    collision = new_ids & (all_ids - moved_ids)
    if collision:
        raise ValueError(
            f"cannot reparent {issue_id} under {new_parent_id}: id collision with {sorted(collision)}"
        )

    # Renaming an id temporarily leaves deps/comments pointing at a non-existent
    # id, so FK enforcement is disabled for the duration of the rewrite.
    fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        for old, new in renames:
            conn.execute("UPDATE issues SET id = ? WHERE id = ?", (new, old))
            conn.execute("UPDATE deps SET from_id = ? WHERE from_id = ?", (new, old))
            conn.execute("UPDATE deps SET to_id = ? WHERE to_id = ?", (new, old))
            conn.execute("UPDATE comments SET issue_id = ? WHERE issue_id = ?", (new, old))
        conn.commit()
    finally:
        conn.execute(f"PRAGMA foreign_keys = {'ON' if fk else 'OFF'}")
    return get_issue(conn, new_base), renames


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
