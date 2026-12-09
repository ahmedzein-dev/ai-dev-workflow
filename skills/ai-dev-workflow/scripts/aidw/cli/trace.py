"""CLI for the read-only engineering reference index."""
import argparse
import json
from pathlib import Path

from aidw.cli.commands import repo_arg
from aidw.core import trace as model


def _row(row: dict) -> list:
    lines = [row["id"]]
    lines += [f"  -> {edge['id']} [{edge['via']}]" + (" DANGLING" if edge["dangling"] else "")
              for edge in row["outgoing"]]
    lines += [f"  <- {edge['id']} [{edge['via']}]" for edge in row["incoming"]]
    return lines


def run(args: argparse.Namespace) -> int:
    repo = Path(repo_arg(args))
    result = model.index(repo) if args.action == "index" else model.refs(repo, args.id)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return 0
    if args.action == "refs":
        print("\n".join(_row(result)))
        return 0
    lines = [line for row in result["records"] for line in _row(row)]
    lines.append(f"Edges: {result['edges']}; dangling: {len(result['dangling'])}")
    if result["unreadable"]:
        lines.append(f"Unreadable: {', '.join(result['unreadable'])} (reference index incomplete)")
    print("\n".join(lines))
    return 0


def register(sub, common):
    commands = sub.add_parser("trace", parents=[common], help="Show who references which engineering record (read-only).")
    actions = commands.add_subparsers(dest="action", required=True)
    p = actions.add_parser("index", help="Every record with its outgoing and incoming references.")
    p.set_defaults(func=run)
    p = actions.add_parser("refs", help="Outgoing and incoming references of one record.")
    p.add_argument("id")
    p.set_defaults(func=run)
