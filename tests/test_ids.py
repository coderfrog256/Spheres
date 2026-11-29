from spheres.ids import ParentError, next_issue_id, parent_of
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


def test_parent_of():
    assert parent_of("sp-1") is None
    assert parent_of("sp-1-1") == "sp-1"
    assert parent_of("sp-1-2-3") == "sp-1-2"
    assert parent_of("sp-50") is None
    assert parent_of("not-an-id") is None
    assert parent_of("sp-1x") is None


def test_task_requires_parent(conn):
    create_issue(conn, "epic", "E")
    try:
        create_issue(conn, "task", "T")
        raise AssertionError("expected ParentError")
    except ParentError as e:
        assert "requires a parent story or bug" in str(e)


def test_task_parent_must_be_story_or_bug(conn):
    create_issue(conn, "epic", "E")
    # task directly under an epic is rejected
    try:
        create_issue(conn, "task", "T", parent_id="sp-1")
        raise AssertionError("expected ParentError")
    except ParentError as e:
        assert "requires a parent story or bug" in str(e)
    # task under a story is fine
    story = create_issue(conn, "story", "S", parent_id="sp-1")
    t = create_issue(conn, "task", "T", parent_id=story["id"])
    assert t["id"] == "sp-1-1-1"
    assert parent_of(t["id"]) == story["id"]
    # task under a top-level bug is fine
    bug = create_issue(conn, "bug", "B")
    t2 = create_issue(conn, "task", "T2", parent_id=bug["id"])
    assert t2["id"] == "sp-2-1"
