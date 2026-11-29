import pytest

from spheres.deps import DepError, add_dep, blocked_issues, ready_issues, rm_dep
from spheres.issues import close_issues, create_issue


def _chain(conn, n=3):
    create_issue(conn, "epic", "E")
    ids = [f"sp-1-{i}" for i in range(1, n + 1)]
    for i in range(n):
        create_issue(conn, "story", f"S{i + 1}", parent_id="sp-1")
    return ids


def test_add_and_rm(conn):
    _chain(conn, 2)
    assert add_dep(conn, "sp-1-1", "sp-1") == "added"
    assert add_dep(conn, "sp-1-1", "sp-1") == "exists"
    assert rm_dep(conn, "sp-1-1", "sp-1") == ["blocks"]
    with pytest.raises(DepError, match="no dependency"):
        rm_dep(conn, "sp-1-1", "sp-1")


def test_self_dep_rejected(conn):
    _chain(conn, 1)
    with pytest.raises(DepError, match="itself"):
        add_dep(conn, "sp-1-1", "sp-1-1")


def test_unknown_id_rejected(conn):
    _chain(conn, 1)
    with pytest.raises(DepError, match="unknown issue"):
        add_dep(conn, "sp-1-1", "sp-99")
    with pytest.raises(DepError, match="unknown issue"):
        add_dep(conn, "sp-99", "sp-1-1")


def test_direct_cycle_rejected(conn):
    _chain(conn, 2)
    add_dep(conn, "sp-1-1", "sp-1-2")
    with pytest.raises(DepError, match="cycle"):
        add_dep(conn, "sp-1-2", "sp-1-1")


def test_transitive_cycle_rejected(conn):
    _chain(conn, 3)
    add_dep(conn, "sp-1-1", "sp-1-2")
    add_dep(conn, "sp-1-2", "sp-1-3")
    with pytest.raises(DepError, match="cycle"):
        add_dep(conn, "sp-1-3", "sp-1-1")


def test_rm_allows_would_be_cycle(conn):
    _chain(conn, 2)
    add_dep(conn, "sp-1-1", "sp-1-2")
    rm_dep(conn, "sp-1-1", "sp-1-2")
    assert add_dep(conn, "sp-1-2", "sp-1-1") == "added"


def test_precedes_does_not_block(conn):
    _chain(conn, 2)
    add_dep(conn, "sp-1-1", "sp-1-2", kind="precedes")
    ready = {r["id"] for r in ready_issues(conn)}
    assert "sp-1-1" in ready and "sp-1-2" in ready
    assert blocked_issues(conn) == []


def test_blocks_does_block(conn):
    _chain(conn, 2)
    add_dep(conn, "sp-1-1", "sp-1-2")
    ready = {r["id"] for r in ready_issues(conn)}
    assert "sp-1-1" not in ready and "sp-1-2" in ready
    blocked = dict((i["id"], [b["id"] for b in bs]) for i, bs in blocked_issues(conn))
    assert blocked == {"sp-1-1": ["sp-1-2"]}


def test_unblocks_on_close(conn):
    _chain(conn, 2)
    add_dep(conn, "sp-1-1", "sp-1-2")
    close_issues(conn, ["sp-1-2"])
    ready = {r["id"] for r in ready_issues(conn)}
    assert "sp-1-1" in ready
    assert blocked_issues(conn) == []


def test_ready_priority_then_creation_order(conn):
    create_issue(conn, "bug", "P2 bug", priority=2)
    create_issue(conn, "epic", "P1 epic", priority=1)
    create_issue(conn, "story", "P0 story", priority=0)
    create_issue(conn, "bug", "P2 bug2", priority=2)
    order = [r["id"] for r in ready_issues(conn)]
    assert order == ["sp-3", "sp-2", "sp-1", "sp-4"]
