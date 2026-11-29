"""sp: Spheres issue tracker command line interface."""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from typing import Sequence

from . import __version__
from .db import WorkspaceNotFound, require_db
from .deps import DepError, add_dep, blocked_issues, open_count, ready_issues, rm_dep
from .ids import ParentError
from .init_workspace import init_workspace
from .issues import add_comment, close_issues, create_issue, get_issue, list_issues, update_issue

TYPE_LABELS = {"epic": "epic", "story": "story", "bug": "bug", "spike": "spike"}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sp",
        description="Spheres: a simple local SQLite issue tracker for agents.",
    )
    parser.add_argument("--version", action="version", version=f"sp {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    p = sub.add_parser("init", help="Initialize a Spheres workspace in the current directory")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("prime", help="Print usage, ready issues, and the memory reminder")
    p.set_defaults(func=cmd_prime)

    p = sub.add_parser("create", help="Create an issue")
    p.add_argument("title")
    p.add_argument("--type", dest="type", required=True, choices=list(TYPE_LABELS))
    p.add_argument("--parent", help="Parent epic ID (e.g. sp-1); gives nested IDs like sp-1-1")
    p.add_argument("--priority", type=int, choices=range(0, 5), default=2, help="0-4, default 2")
    p.add_argument("--description", default="")
    p.set_defaults(func=cmd_create)

    p = sub.add_parser("show", help="Show issue details, dependencies, and comments")
    p.add_argument("id")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("list", help="List issues")
    p.add_argument("--type", dest="type", choices=list(TYPE_LABELS))
    p.add_argument("--status", choices=["open", "closed"], default="open")
    p.add_argument("--parent", help="Direct children of this issue")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--assigned", action="store_true")
    group.add_argument("--unassigned", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("ready", help="List open issues with no open blocking dependencies")
    p.set_defaults(func=cmd_ready)

    p = sub.add_parser("blocked", help="List open issues blocked by open dependencies")
    p.set_defaults(func=cmd_blocked)

    p = sub.add_parser("comment", help="Add a comment to an issue")
    p.add_argument("id")
    p.add_argument("text")
    p.set_defaults(func=cmd_comment)

    p = sub.add_parser("dep", help="Manage dependencies")
    dep_sub = p.add_subparsers(dest="dep_command", metavar="<add|rm>")
    dp = dep_sub.add_parser("add", help="Declare that <id> depends on <dep>")
    dp.add_argument("id")
    dp.add_argument("dep")
    dp.add_argument("--precedes", action="store_true", help="Advisory ordering instead of a hard block")
    dp.set_defaults(func=cmd_dep)
    dp = dep_sub.add_parser("rm", help="Remove a dependency edge")
    dp.add_argument("id")
    dp.add_argument("dep")
    dp.set_defaults(func=cmd_dep)
    p.set_defaults(func=lambda ns: p.error("specify 'add' or 'rm'"))

    p = sub.add_parser("update", help="Update issue fields or claim/unclaim")
    p.add_argument("id")
    p.add_argument("--title")
    p.add_argument("--description")
    p.add_argument("--priority", type=int, choices=range(0, 5))
    p.add_argument("--assignee", help="Set assignee")
    p.add_argument("--claim", action="store_true", help="Assign to the current user")
    p.add_argument("--unclaim", action="store_true", help="Clear the assignee")
    p.set_defaults(func=cmd_update)

    p = sub.add_parser("close", help="Close one or more issues")
    p.add_argument("ids", nargs="+", metavar="id")
    p.add_argument("--comment", help="Add a comment to each issue before closing (e.g. a closure reason)")
    p.set_defaults(func=cmd_close)

    return parser


def cmd_init(ns: argparse.Namespace) -> int:
    for path, action in init_workspace("."):
        print(f"sp init: {action}: {path}")
    print("sp init: workspace ready — run 'sp prime' for usage")
    return 0


def _open() -> sqlite3.Connection | None:
    try:
        return require_db(".")
    except WorkspaceNotFound as e:
        print(f"sp: {e}", file=sys.stderr)
        return None


def _fail(message: str) -> int:
    print(f"sp: {message}", file=sys.stderr)
    return 1


def cmd_create(ns: argparse.Namespace) -> int:
    conn = _open()
    if conn is None:
        return 1
    try:
        row = create_issue(conn, ns.type, ns.title, ns.parent, ns.priority, ns.description)
    except (ValueError, ParentError) as e:
        return _fail(str(e))
    print(f"✓ Created {row['id']} [{row['type']}] {row['title']} (P{row['priority']})")
    return 0


def _format_issue_line(row: sqlite3.Row) -> str:
    mark = "○" if row["status"] == "open" else "✓"
    assignee = f"  ({row['assignee']})" if row["assignee"] else ""
    return f"{mark} {row['id']} [{row['type']}] {row['title']}  P{row['priority']}{assignee}"


def cmd_list(ns: argparse.Namespace) -> int:
    conn = _open()
    if conn is None:
        return 1
    assigned = True if ns.assigned else (False if ns.unassigned else None)
    rows = list_issues(conn, ns.type, ns.status, ns.parent, assigned)
    for row in rows:
        print(_format_issue_line(row))
    if not rows:
        print(f"(no {ns.status} issues found)")
    return 0


def _issue_exists(conn: sqlite3.Connection, issue_id: str) -> bool:
    return get_issue(conn, issue_id) is not None


def cmd_show(ns: argparse.Namespace) -> int:
    conn = _open()
    if conn is None:
        return 1
    row = get_issue(conn, ns.id)
    if row is None:
        return _fail(f"unknown issue id: {ns.id}")

    print(f"{row['id']} [{row['type']}] {row['title']}")
    assignee = row["assignee"] or "-"
    closed = row["closed_at"] or "-"
    print(f"  status: {row['status']}   priority: P{row['priority']}   assignee: {assignee}")
    print(f"  created: {row['created_at']}   closed: {closed}")
    if row["description"]:
        for line in row["description"].splitlines():
            print(f"  {line}")

    def _dep_lines(direction: str, kind: str) -> list[str]:
        query = (
            "SELECT i.id, i.title, i.status, d.kind FROM deps d JOIN issues i ON i.id = d.to_id "
            "WHERE d.from_id = ? AND d.kind = ?"
            if direction == "depends on"
            else
            "SELECT i.id, i.title, i.status, d.kind FROM deps d JOIN issues i ON i.id = d.from_id "
            "WHERE d.to_id = ? AND d.kind = ?"
        )
        out = []
        for d in conn.execute(query, (ns.id, kind)):
            mark = "○" if d["status"] == "open" else "✓"
            out.append(f"  {mark} {d['id']} {d['title']}")
        return out

    for heading, direction in (("Blocked by:", "depends on"), ("Blocks:", "is depended on by")):
        lines = _dep_lines(direction, "blocks")
        print(f"  {heading}" + ("" if lines else " (none)"))
        for line in lines:
            print(line)
    for heading, direction in (("Precedes (advisory):", "is depended on by"), ("Preceded by (advisory):", "depends on")):
        lines = _dep_lines(direction, "precedes")
        if lines:
            print(f"  {heading}")
            for line in lines:
                print(line)

    comments = conn.execute(
        "SELECT id, body, created_at FROM comments WHERE issue_id = ? ORDER BY id", (ns.id,)
    ).fetchall()
    print(f"  comments: {len(comments)}")
    for c in comments:
        print(f"    [{c['created_at']}]")
        for line in c["body"].splitlines():
            print(f"      {line}")
    return 0


def cmd_comment(ns: argparse.Namespace) -> int:
    conn = _open()
    if conn is None:
        return 1
    try:
        c = add_comment(conn, ns.id, ns.text)
    except KeyError:
        return _fail(f"unknown issue id: {ns.id}")
    print(f"✓ Comment {c['id']} added to {ns.id}")
    return 0


def cmd_update(ns: argparse.Namespace) -> int:
    conn = _open()
    if conn is None:
        return 1
    fields: dict = {}
    if ns.title is not None:
        fields["title"] = ns.title
    if ns.description is not None:
        fields["description"] = ns.description
    if ns.priority is not None:
        fields["priority"] = ns.priority
    if ns.claim or ns.assignee is not None:
        fields["assignee"] = ns.assignee if ns.assignee is not None else os.environ.get("USER", "unknown")
    if ns.unclaim:
        if ns.claim or ns.assignee is not None:
            return _fail("--unclaim cannot be combined with --claim/--assignee")
        fields["assignee"] = None
    if not fields:
        return _fail("nothing to update (use --title, --description, --priority, --assignee, --claim, or --unclaim)")
    try:
        update_issue(conn, ns.id, fields)
    except KeyError:
        return _fail(f"unknown issue id: {ns.id}")
    print(f"✓ Updated {ns.id} ({', '.join(fields)})")
    return 0


def cmd_close(ns: argparse.Namespace) -> int:
    conn = _open()
    if conn is None:
        return 1
    try:
        if ns.comment:
            for issue_id in ns.ids:
                add_comment(conn, issue_id, ns.comment)
        rows = close_issues(conn, ns.ids)
    except KeyError as e:
        return _fail(f"unknown issue id: {e.args[0]}")
    for row in rows:
        commented = " (+ comment)" if ns.comment else ""
        print(f"✓ Closed {row['id']} {row['title']}{commented}")
    return 0


def cmd_dep(ns: argparse.Namespace) -> int:
    conn = _open()
    if conn is None:
        return 1
    if ns.dep_command == "add":
        kind = "precedes" if ns.precedes else "blocks"
        try:
            result = add_dep(conn, ns.id, ns.dep, kind)
        except DepError as e:
            return _fail(str(e))
        if result == "exists":
            print(f"= already declared: {ns.id} depends on {ns.dep} ({kind})")
        else:
            print(f"✓ {ns.id} depends on {ns.dep} ({kind})")
    else:
        try:
            kinds = rm_dep(conn, ns.id, ns.dep)
        except DepError as e:
            return _fail(str(e))
        for kind in kinds:
            print(f"✓ removed: {ns.id} no longer depends on {ns.dep} ({kind})")
    return 0


def cmd_ready(ns: argparse.Namespace) -> int:
    conn = _open()
    if conn is None:
        return 1
    rows = ready_issues(conn)
    for row in rows:
        print(_format_issue_line(row))
    if not rows:
        print("(nothing ready — all open issues are blocked)")
    return 0


def cmd_blocked(ns: argparse.Namespace) -> int:
    conn = _open()
    if conn is None:
        return 1
    blocked = blocked_issues(conn)
    for issue, blockers in blocked:
        print(_format_issue_line(issue))
        for b in blockers:
            mark = "○" if b["status"] == "open" else "✓"
            print(f"    blocked by: {mark} {b['id']} {b['title']}")
    if not blocked:
        print("(no blocked issues)")
    return 0


PRIME_USAGE = """Usage (sp):
  sp create "Title" --type=epic|story|bug|spike [--parent sp-1] [--priority 0-4] [--description ...]
  sp show <id> · sp list [--type T] [--status open|closed] [--parent sp-1] [--assigned|--unassigned]
  sp ready · sp blocked · sp comment <id> "text" · sp close <id...> [--comment "closure reason"]
  sp dep add <id> <dep> [--precedes] · sp dep rm <id> <dep>
  sp update <id> [--title ...|--description ...|--priority N|--assignee NAME|--claim|--unclaim]"""


def cmd_prime(ns: argparse.Namespace) -> int:
    conn = _open()
    if conn is None:
        return 1
    print("# sp prime — Spheres context")
    print()
    print(PRIME_USAGE)
    print()
    ready = ready_issues(conn)
    total = open_count(conn)
    blocked = len(blocked_issues(conn))
    print(f"Ready to work ({len(ready)}):")
    if ready:
        for row in ready:
            print(f"  ○ {row['id']} [{row['type']}] {row['title']}  P{row['priority']}")
    else:
        print("  (nothing ready — all open issues are blocked)")
    print()
    print(f"Open: {total} total · {blocked} blocked")
    print()
    print("📝 Memory: durable notes belong in .agents/memory/ — read MEMORY.md there and")
    print("   add markdown files for facts or behaviors worth revisiting later.")
    return 0



def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    ns = parser.parse_args(argv)
    if ns.command is None:
        parser.print_help()
        return 1
    return ns.func(ns)


if __name__ == "__main__":
    sys.exit(main())
