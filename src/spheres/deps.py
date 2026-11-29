"""Dependency edges and ready/blocked computation for Spheres."""

from __future__ import annotations

import sqlite3

KINDS = ("blocks", "precedes")


class DepError(ValueError):
    pass


def _issue_ids(conn: sqlite3.Connection) -> set[str]:
    return {r[0] for r in conn.execute("SELECT id FROM issues")}


def add_dep(conn: sqlite3.Connection, from_id: str, to_id: str, kind: str = "blocks") -> str:
    """Declare that from_id depends on to_id. Returns 'added' or 'exists'."""
    if kind not in KINDS:
        raise DepError(f"invalid dependency kind: {kind}")
    ids = _issue_ids(conn)
    for issue_id in (from_id, to_id):
        if issue_id not in ids:
            raise DepError(f"unknown issue id: {issue_id}")
    if from_id == to_id:
        raise DepError(f"an issue cannot depend on itself: {from_id}")
    if kind == "blocks" and _creates_cycle(conn, from_id, to_id):
        raise DepError(f"dependency would create a cycle: {from_id} -> {to_id}")
    existing = conn.execute(
        "SELECT 1 FROM deps WHERE from_id = ? AND to_id = ? AND kind = ?", (from_id, to_id, kind)
    ).fetchone()
    if existing:
        return "exists"
    conn.execute("INSERT INTO deps (from_id, to_id, kind) VALUES (?, ?, ?)", (from_id, to_id, kind))
    conn.commit()
    return "added"


def rm_dep(conn: sqlite3.Connection, from_id: str, to_id: str) -> list[str]:
    """Remove dependency edges between the pair (any kind). Returns the removed kinds."""
    rows = conn.execute(
        "SELECT kind FROM deps WHERE from_id = ? AND to_id = ?", (from_id, to_id)
    ).fetchall()
    if not rows:
        raise DepError(f"no dependency from {from_id} to {to_id}")
    conn.execute("DELETE FROM deps WHERE from_id = ? AND to_id = ?", (from_id, to_id))
    conn.commit()
    return [r[0] for r in rows]


def _creates_cycle(conn: sqlite3.Connection, from_id: str, to_id: str) -> bool:
    """True if to_id transitively depends on from_id via blocks edges (so adding from_id -> to_id closes a loop)."""
    stack = [to_id]
    seen: set[str] = set()
    while stack:
        current = stack.pop()
        if current == from_id:
            return True
        if current in seen:
            continue
        seen.add(current)
        for (dep_id,) in conn.execute(
            "SELECT to_id FROM deps WHERE from_id = ? AND kind = 'blocks'", (current,)
        ):
            stack.append(dep_id)
    return False


def ready_issues(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Open issues whose blocking dependencies are all closed, ordered by priority then creation."""
    return conn.execute(
        """
        SELECT i.* FROM issues i
        WHERE i.status = 'open'
          AND NOT EXISTS (
            SELECT 1 FROM deps d JOIN issues b ON b.id = d.to_id
            WHERE d.from_id = i.id AND d.kind = 'blocks' AND b.status = 'open'
          )
        ORDER BY i.priority, i.created_at, i.id
        """
    ).fetchall()


def blocked_issues(conn: sqlite3.Connection) -> list[tuple[sqlite3.Row, list[sqlite3.Row]]]:
    """Open issues with at least one open blocking dependency, each with its blocker rows."""
    issues = conn.execute(
        """
        SELECT DISTINCT i.* FROM issues i
        JOIN deps d ON d.from_id = i.id AND d.kind = 'blocks'
        JOIN issues b ON b.id = d.to_id AND b.status = 'open'
        WHERE i.status = 'open'
        ORDER BY i.id
        """
    ).fetchall()
    result = []
    for issue in issues:
        blockers = conn.execute(
            """
            SELECT b.* FROM deps d JOIN issues b ON b.id = d.to_id
            WHERE d.from_id = ? AND d.kind = 'blocks' AND b.status = 'open'
            ORDER BY b.id
            """,
            (issue["id"],),
        ).fetchall()
        result.append((issue, blockers))
    return result


def open_count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM issues WHERE status = 'open'").fetchone()[0]
