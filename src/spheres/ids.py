"""Issue ID generation: sp-N for top level, sp-N-M for children (arbitrary depth)."""

from __future__ import annotations

import re
import sqlite3

_TOP_RE = re.compile(r"^sp-(\d+)$")


class ParentError(ValueError):
    pass


def _validate_parent(conn: sqlite3.Connection, parent_id: str) -> None:
    row = conn.execute("SELECT id, type FROM issues WHERE id = ?", (parent_id,)).fetchone()
    if row is None:
        raise ParentError(f"unknown parent id: {parent_id}")
    if row["type"] != "epic":
        raise ParentError(f"parent {parent_id} is a {row['type']}, but --parent must be an epic")


def next_issue_id(conn: sqlite3.Connection, parent_id: str | None = None) -> str:
    """Return the next available issue ID, optionally nested under a parent epic."""
    if parent_id is not None:
        _validate_parent(conn, parent_id)
        child_re = re.compile(re.escape(parent_id) + r"-(\d+)$")
        seq = 0
        for (issue_id,) in conn.execute("SELECT id FROM issues"):
            m = child_re.fullmatch(issue_id)
            if m:
                seq = max(seq, int(m.group(1)))
        return f"{parent_id}-{seq + 1}"

    seq = 0
    for (issue_id,) in conn.execute("SELECT id FROM issues"):
        m = _TOP_RE.fullmatch(issue_id)
        if m:
            seq = max(seq, int(m.group(1)))
    return f"sp-{seq + 1}"
