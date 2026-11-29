"""sp: Spheres issue tracker command line interface."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from . import __version__
from .init_workspace import init_workspace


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
    p.set_defaults(func=_stub("prime"))

    p = sub.add_parser("create", help="Create an issue")
    p.add_argument("title")
    p.add_argument("--type", dest="type", required=True, choices=["epic", "story", "bug", "spike"])
    p.add_argument("--parent", help="Parent epic ID (e.g. sp-1); gives sp-1-N IDs")
    p.add_argument("--priority", type=int, choices=range(0, 5), default=2, help="0-4, default 2")
    p.add_argument("--description", default="")
    p.set_defaults(func=_stub("create"))

    p = sub.add_parser("show", help="Show issue details, dependencies, and comments")
    p.add_argument("id")
    p.set_defaults(func=_stub("show"))

    p = sub.add_parser("list", help="List issues")
    p.add_argument("--type", dest="type", choices=["epic", "story", "bug", "spike"])
    p.add_argument("--status", choices=["open", "closed"], default="open")
    p.add_argument("--parent")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--assigned", action="store_true")
    group.add_argument("--unassigned", action="store_true")
    p.set_defaults(func=_stub("list"))

    p = sub.add_parser("ready", help="List open issues with no open blocking dependencies")
    p.set_defaults(func=_stub("ready"))

    p = sub.add_parser("blocked", help="List open issues blocked by open dependencies")
    p.set_defaults(func=_stub("blocked"))

    p = sub.add_parser("comment", help="Add a comment to an issue")
    p.add_argument("id")
    p.add_argument("text")
    p.set_defaults(func=_stub("comment"))

    p = sub.add_parser("dep", help="Manage dependencies")
    dep_sub = p.add_subparsers(dest="dep_command", metavar="<add|rm>")
    dp = dep_sub.add_parser("add", help="Declare that <id> depends on <dep>")
    dp.add_argument("id")
    dp.add_argument("dep")
    dp.add_argument("--precedes", action="store_true", help="Advisory ordering instead of a hard block")
    dp.set_defaults(func=_stub("dep add"))
    dp = dep_sub.add_parser("rm", help="Remove a dependency edge")
    dp.add_argument("id")
    dp.add_argument("dep")
    dp.set_defaults(func=_stub("dep rm"))
    p.set_defaults(func=lambda ns: p.error("specify 'add' or 'rm'"))

    p = sub.add_parser("update", help="Update issue fields or claim/unclaim")
    p.add_argument("id")
    p.add_argument("--title")
    p.add_argument("--description")
    p.add_argument("--priority", type=int, choices=range(0, 5))
    p.add_argument("--assignee", help="Set assignee (with --unclaim this is ignored)")
    p.add_argument("--claim", action="store_true", help="Assign to the current user")
    p.add_argument("--unclaim", action="store_true", help="Clear the assignee")
    p.set_defaults(func=_stub("update"))

    p = sub.add_parser("close", help="Close one or more issues")
    p.add_argument("ids", nargs="+", metavar="id")
    p.set_defaults(func=_stub("close"))

    return parser


def cmd_init(ns: argparse.Namespace) -> int:
    for path, action in init_workspace("."):
        print(f"sp init: {action}: {path}")
    print("sp init: workspace ready — run 'sp prime' for usage")
    return 0


def _stub(name: str):
    def handler(ns: argparse.Namespace) -> int:
        print(f"sp: {name}: not implemented yet", file=sys.stderr)
        return 1

    return handler


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    ns = parser.parse_args(argv)
    if ns.command is None:
        parser.print_help()
        return 1
    return ns.func(ns)


if __name__ == "__main__":
    sys.exit(main())
