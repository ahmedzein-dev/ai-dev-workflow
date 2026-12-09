"""Topic applicability report command."""
import argparse
import json

from aidw.cli.helpers import require_task
from aidw.core import topics


def run(args: argparse.Namespace) -> int:
    repo, _, state = require_task(args)
    result = topics.build(repo, state)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(topics.render(result))
    return 0


def register(sub, common):
    p = sub.add_parser("topics", parents=[common],
                       help="Show the profile topics of a task and whether each applies (read-only).")
    p.add_argument("task")
    p.set_defaults(func=run)
