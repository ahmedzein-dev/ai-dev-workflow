"""Question ledger command."""
import argparse
import json

from aidw.cli.commands import repo_arg
from aidw.constants import STAGES
from aidw.core import questions
from aidw.store.engineering import EngineeringStore
from pathlib import Path


def run(args: argparse.Namespace) -> int:
    store = EngineeringStore(Path(repo_arg(args)))
    result: object
    if args.action == "list":
        result = questions.list_questions(store)
    elif args.action == "rebuild":
        store.rebuild_question_view()
        result = {"view": "questions.md"}
    elif args.action == "ask":
        result = questions.ask(store, args.key, args.text, args.type, args.why, args.impact, args.needed_by)
    else:
        result = questions.dispose(store, args.id, args.revision, args.action, args.text, args.source)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


def register(sub, common):
    p = sub.add_parser("questions", parents=[common], help="Record and review engineering questions.")
    actions = p.add_subparsers(dest="action", required=True)
    for name in ("list", "rebuild"):
        actions.add_parser(name).set_defaults(func=run)
    ask = actions.add_parser("ask")
    ask.set_defaults(func=run)
    ask.add_argument("key")
    ask.add_argument("text")
    ask.add_argument("--type", choices=questions.KINDS, required=True)
    ask.add_argument("--why", required=True)
    ask.add_argument("--impact", choices=questions.IMPACTS, required=True)
    ask.add_argument("--needed-by", choices=STAGES, required=True)
    for name in questions.DISPOSITIONS:
        p = actions.add_parser(name)
        p.set_defaults(func=run)
        p.add_argument("id")
        p.add_argument("text")
        p.add_argument("--source", required=True, help="Source, assumption basis or deferral reason.")
        p.add_argument("--revision", required=True)
