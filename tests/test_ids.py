from spheres.ids import ParentError, next_issue_id
from spheres.issues import create_issue


def test_top_level_sequence(conn):
    assert next_issue_id(conn) == "sp-1"
    create_issue(conn, "epic", "A")
    create_issue(conn, "bug", "B")
    assert next_issue_id(conn) == "sp-3"


def test_nested_under_epic(conn):
    create_issue(conn, "epic", "A")
    create_issue(conn, "epic", "B")
    assert next_issue_id(conn, "sp-1") == "sp-1-1"
    row = create_issue(conn, "story", "S", parent_id="sp-1")
    assert row["id"] == "sp-1-1"
    row = create_issue(conn, "story", "S2", parent_id="sp-2")
    assert row["id"] == "sp-2-1"
    row = create_issue(conn, "story", "S3", parent_id="sp-1")
    assert row["id"] == "sp-1-2"


def test_interleaved_sequences(conn):
    create_issue(conn, "epic", "A")
    create_issue(conn, "story", "S", parent_id="sp-1")
    create_issue(conn, "epic", "B")
    row = create_issue(conn, "story", "S2", parent_id="sp-2")
    assert row["id"] == "sp-2-1"
    assert next_issue_id(conn) == "sp-3"


def test_parent_must_be_epic(conn):
    create_issue(conn, "epic", "A")
    create_issue(conn, "story", "S", parent_id="sp-1")
    try:
        next_issue_id(conn, "sp-1-1")
        raise AssertionError("expected ParentError")
    except ParentError as e:
        assert "must be an epic" in str(e)


def test_parent_must_exist(conn):
    try:
        next_issue_id(conn, "sp-9")
        raise AssertionError("expected ParentError")
    except ParentError as e:
        assert "unknown parent" in str(e)
