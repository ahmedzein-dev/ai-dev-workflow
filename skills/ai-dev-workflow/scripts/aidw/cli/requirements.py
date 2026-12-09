"""CLI for requirements records."""
import argparse
import json
from pathlib import Path

from aidw.cli.commands import repo_arg
from aidw.core import baseline
from aidw.core import requirements as model
from aidw.errors import WorkflowError
from aidw.records.engineering import identity
from aidw.store.engineering import EngineeringStore


def run(args: argparse.Namespace) -> int:
    if getattr(args, "target_status", None) is not None:
        raise WorkflowError(model.STATUS_INPUT)
    store = EngineeringStore(Path(repo_arg(args)))
    family = 'REQ' if not hasattr(args, "family") else args.family
    result: object
    if args.action == "baseline":
        result = model.baseline_report(store.repo, args.task)
    elif args.action == "list":
        result = [model.view(record) for record in store.list_records(family)]
    elif args.action == "map":
        result = model.spec_map(store, repo_arg(args), args.task)
    elif args.action == "show":
        result = model.view(store.read(args.id))
    else:
        family = identity(args.id)[0] if args.action == "edit" else family
        changes = {key: getattr(args, key) for key in {k for fields in model.FIELDS.values() for k in fields}
                   if getattr(args, key) is not None}
        result = model.write(store, family, changes, record_id=getattr(args, "id", None),
                             revision=getattr(args, "revision", None), add_refs=args.ref or (),
                             remove_refs=getattr(args, "unref", None) or ())
    if args.action in ("list", "show", "create", "edit"):
        # target_status is derived on every read from the baseline receipt; it is never stored.
        status, problem = baseline.context(store.repo)
        rows = result if isinstance(result, list) else [result]
        for row in rows:
            baseline.annotate(row, status, problem)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


def register(sub, common):
    commands = sub.add_parser('requirements', parents=[common], help="Manage existing engineering records.")
    actions = commands.add_subparsers(dest="action", required=True)
    for name in ("list", "show", "create", "edit", "map", "baseline"):
        p = actions.add_parser(name)
        p.set_defaults(func=run)
        if name in ("list", "create") and len(model.FIELDS) > 1:
            p.add_argument("family", choices=tuple(model.FIELDS))
        if name == "map":
            p.add_argument("--task", required=True)
        if name == "baseline":
            p.add_argument("--task", help="Also list REQ records mapped to this spec's FR items whose target is proposed.")
        if name in ("show", "edit"):
            p.add_argument("id")
        if name == "edit":
            p.add_argument("--revision", "--expect-revision", dest="revision", required=True)
            p.add_argument("--unref", action="append", metavar="ID", help="Remove a reference (repeatable).")
        if name in ("create", "edit"):
            p.add_argument("--ref", action="append", metavar="ID", help="Add a reference to an existing record (repeatable).")
            # Accepted only to refuse it clearly: target status is derived, never stored.
            p.add_argument("--target-status", help=argparse.SUPPRESS)
            for key in sorted({field for fields in model.FIELDS.values() for field in fields}):
                p.add_argument("--" + key.replace("_", "-"), action="append" if key == "verification_refs" else "store")
