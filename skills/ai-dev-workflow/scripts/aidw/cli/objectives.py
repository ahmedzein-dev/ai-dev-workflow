"""CLI for business objective (OBJ) records."""
import argparse
import json
from pathlib import Path

from aidw.cli.commands import repo_arg
from aidw.core import objectives as model
from aidw.errors import WorkflowError
from aidw.records.engineering import parse_json
from aidw.store.engineering import EngineeringStore

OPTIONS = {"statement": "statement", "stakeholder": "stakeholders", "success_metric": "success_metrics",
           "scope_mvp": "scope_mvp", "scope_future": "scope_future", "failure_impact": "failure_impact"}


def _changes(args: argparse.Namespace) -> dict:
    changes = {}
    for option, field in OPTIONS.items():
        value = getattr(args, option)
        if value is None:
            continue
        if option == "success_metric":
            try:
                value = [parse_json(item) for item in value]
            except WorkflowError:
                raise WorkflowError("--success-metric takes a JSON object, for example "
                                    '\'{"name": "p95 latency", "unit": "ms", "baseline": 900}\'.') from None
        changes[field] = value
    return changes


def run(args: argparse.Namespace) -> int:
    store = EngineeringStore(Path(repo_arg(args)))
    result: object
    if args.action == "list":
        result = [model.view(record) for record in store.list_records("OBJ")]
    elif args.action == "show":
        result = model.view(store.read(args.id))
    else:
        result = model.write(store, _changes(args), record_id=getattr(args, "id", None),
                             revision=getattr(args, "revision", None), add_refs=args.ref or (),
                             remove_refs=getattr(args, "unref", None) or ())
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


def register(sub, common):
    commands = sub.add_parser("objectives", parents=[common], help="Manage business objective (OBJ) records.")
    actions = commands.add_subparsers(dest="action", required=True)
    for name in ("list", "show", "create", "edit"):
        p = actions.add_parser(name)
        p.set_defaults(func=run)
        if name in ("show", "edit"):
            p.add_argument("id")
        if name == "edit":
            p.add_argument("--revision", "--expect-revision", dest="revision", required=True)
            p.add_argument("--unref", action="append", metavar="ID", help="Remove a reference (repeatable).")
        if name in ("create", "edit"):
            p.add_argument("--ref", action="append", metavar="ID", help="Add a reference to an existing record (repeatable).")
            p.add_argument("--statement")
            p.add_argument("--failure-impact")
            for option in ("stakeholder", "scope-mvp", "scope-future"):
                p.add_argument("--" + option, action="append", help="Repeatable; replaces the stored list on edit.")
            p.add_argument("--success-metric", action="append", metavar="JSON",
                           help="Metric object (repeatable; replaces the stored list on edit).")
