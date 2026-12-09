"""Question ledger command."""
import argparse
import json

from aidw.cli.commands import repo_arg
from aidw.constants import SLUG_RE, STAGES
from aidw.core import questions
from aidw.errors import WorkflowError
from aidw.store.engineering import EngineeringStore
from aidw.store.state import load_state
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
        result = questions.ask(store, args.key, args.text, args.type, args.why, args.impact, args.needed_by,
                               refs=args.ref, because=args.because)
    elif args.action in ("next", "check", "discover"):
        result = _read_only(store, args)
    elif args.action == "unknown":
        options = []
        for item in args.option:
            label, sep, effect = item.partition("=")
            options.append((label, effect if sep else ""))
        result = questions.unknown(store, args.id, args.revision, args.owner, options, args.recommendation)
        if not getattr(args, "json", False):
            print(result["message"])
            return 0
    else:
        result = questions.dispose(store, args.id, args.revision, args.action, args.text, args.source)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


def _read_only(store: EngineeringStore, args: argparse.Namespace) -> object:
    records = questions.list_questions(store)
    revisions = questions.revisions_for(store, records)
    if args.action == "check":
        return questions.check(records, revisions)
    if getattr(args, "task", None) and not SLUG_RE.fullmatch(args.task):
        raise WorkflowError("Task names use lowercase letters, digits and hyphens.")
    state = load_state(store.repo, args.task) if getattr(args, "task", None) else None
    if args.action == "discover":
        if state is None:
            raise WorkflowError("Name the task with --task.")
        proposals = questions.discover(store.repo, state, records)
        if args.record:
            created = [questions.ask(store, row["key"], row["text"], "requirement", row["why"], "medium",
                                     "SPEC_APPROVAL") for row in proposals["proposals"] if row["core"]]
            proposals["recorded"] = [row["id"] for row in created]
            proposals["note"] = ("Only the core topics were recorded. The others are candidates: record one with "
                                 "`questions ask` only when it is relevant and the code cannot answer it.")
        return proposals
    depth = (state or {}).get("depth", {}).get("resolved")
    result = questions.next_questions(records, revisions, stage=(state or {}).get("stage"), depth=depth,
                                      show_all=args.all)
    if state is not None and not depth:
        result["note"] = "Task depth is unresolved; Standard budget applied."
    return result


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
    ask.add_argument("--ref", action="append", help="Record this question depends on (repeatable).")
    ask.add_argument("--because", help="A changed record that justifies asking a settled question again.")
    nxt = actions.add_parser("next", help="Open questions needed by the next approval gate.")
    nxt.set_defaults(func=run)
    nxt.add_argument("--task")
    nxt.add_argument("--all", action="store_true", help="Also list questions hidden by the budget or needed later.")
    actions.add_parser("check", help="Report contradictions, re-ask triggers, repeats.").set_defaults(func=run)
    disc = actions.add_parser("discover", help="Propose profile topics not yet asked, scaled by depth.")
    disc.set_defaults(func=run)
    disc.add_argument("--task", required=True)
    disc.add_argument("--record", action="store_true", help="Record the proposals as open questions.")
    unk = actions.add_parser("unknown", help="Forward an unknown to its owner as a ready-to-send message.")
    unk.set_defaults(func=run)
    unk.add_argument("id")
    unk.add_argument("--owner", choices=questions.OWNERS, required=True)
    unk.add_argument("--option", action="append", required=True, help="LABEL=EFFECT (repeatable).")
    unk.add_argument("--recommendation", required=True)
    unk.add_argument("--revision", required=True)
    for name in questions.DISPOSITIONS:
        p = actions.add_parser(name)
        p.set_defaults(func=run)
        p.add_argument("id")
        p.add_argument("text")
        p.add_argument("--source", required=True, help="Source, assumption basis or deferral reason.")
        p.add_argument("--revision", required=True)
