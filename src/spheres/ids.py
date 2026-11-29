"""Issue ID generation: sp-N for top level, sp-N-M for children (arbitrary depth)."""

from __future__ import annotations

import re
import sqlite3

_TOP_RE = re.compile(r"^sp-(\d+)$")

# Parent types allowed for each child type. A child type absent from this map
# follows the default rule: its parent must be an epic.
TASK_PARENT_TYPES = ("story", "bug")


class ParentError(ValueError):
    pass


def _article(word: str) -> str:
    return "an" if word[0].lower() in "aeiou" else "a"


def _validate_parent(conn: sqlite3.Connection, parent_id: str, child_type: str | None = None) -> None:
    """Ensure parent_id exists and is a valid parent for an issue of child_type."""
    row = conn.execute("SELECT id, type FROM issues WHERE id = ?", (parent_id,)).fetchone()
    if row is None:
        raise ParentError(f"unknown parent id: {parent_id}")
    parent_type = row["type"]
    if child_type == "task":
        if parent_type not in TASK_PARENT_TYPES:
            raise ParentError(
                f"a task requires a parent story or bug, but {parent_id} is {_article(parent_type)} {parent_type}"
            )
    elif parent_type != "epic":
        raise ParentError(
            f"parent {parent_id} is {_article(parent_type)} {parent_type}, but --parent must be an epic"
        )


def require_parent_for(child_type: str, parent_id: str | None) -> None:
    """Raise if a child type requires a parent but none was given."""
    if child_type == "task" and parent_id is None:
        raise ParentError("a task requires a parent story or bug (pass --parent <story-or-bug>)")


def next_issue_id(conn: sqlite3.Connection, parent_id: str | None = None, child_type: str | None = None) -> str:
    """Return the next available issue ID, optionally nested under a valid parent."""
    if parent_id is not None:
        _validate_parent(conn, parent_id, child_type)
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


def parent_of(issue_id: str) -> str | None:
    """Return the parent id implied by an issue id, or None for a top-level id.

    IDs nest as sp-N (top level) or sp-N-M(-K...); the parent is the id with its
    trailing numeric segment removed, so sp-1-2 -> sp-1 and sp-1-2-3 -> sp-1-2.
    """
    parts = issue_id.split("-")
    if len(parts) < 3:
        return None
    if parts[0] != "sp" or not all(p.isdigit() for p in parts[1:]):
        return None
    return "-".join(parts[:-1])
