"""Opt-in engineering approval commands."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from aidw.cli.commands import repo_arg
from aidw.cli.decisions import presentation_for_review
from aidw.core import generic_approvals as approvals
from aidw.errors import WorkflowError
from aidw.infra.text import agent_name
from aidw.infra.secrets import assert_no_secrets


def run(args: argparse.Namespace) -> int:
    repo = Path(repo_arg(args))
    agent = agent_name(args)
    assert_no_secrets(agent, "the agent identity")
    if args.action == "status":
        result = approvals.status(repo, args.scope, args.target, history=args.history)
    else:
        review = approvals.prepare(repo, args.scope, args.target)
        summary = presentation_for_review(repo, review.scope, [m["target"] for m in review.members])
        if args.action == "review":
            result = {"scope": review.scope, "members": review.members, "manifest_sha256": review.manifest,
                      "confirmation": review.token}
            if summary is not None:
                result = {"presentation": summary, **result}
        elif args.interactive:
            if args.confirm or not (sys.stdin.isatty() and sys.stdout.isatty()):
                raise WorkflowError("A1 approval requires an interactive terminal for review and confirmation.")
            try:
                if summary is not None:
                    print(summary)
                print(review.render())
                token = input(f"To confirm, enter the exact confirmation fingerprint {review.token}: ")
            except (EOFError, KeyboardInterrupt):
                raise WorkflowError("Approval cancelled.") from None
            if token != review.token:
                raise WorkflowError("Approval cancelled or confirmation does not match.")
            result = approvals._confirm(repo, review, token, evidence="Explicit terminal confirmation", channel="A1")
        else:
            if not args.confirm:
                raise WorkflowError("Supply the fingerprint printed by review with --confirm.")
            result = approvals.confirm(repo, review, args.confirm, evidence=args.evidence)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


def register(sub, common):
    commands = sub.add_parser("engineering-approvals", parents=[common],
                              help="Review, record and inspect hash-bound engineering approvals.")
    actions = commands.add_subparsers(dest="action", required=True)
    for verb in ("review", "approve", "status"):
        parser = actions.add_parser(verb)
        parser.set_defaults(func=run)
        parser.add_argument("scope", help="single:TARGET or set:ID")
        parser.add_argument("--target", action="append", default=[], help="Repeat canonical decision targets for a set.")
        if verb == "status":
            parser.add_argument("--history", action="store_true", help="Show validated historical snapshots.")
        if verb == "approve":
            mode = parser.add_mutually_exclusive_group(required=True)
            mode.add_argument("--interactive", action="store_true", help="Review and confirm directly at the terminal.")
            mode.add_argument("--evidence", help="Record the actual approval evidence (A0).")
            parser.add_argument("--confirm", help="The fingerprint shown by the prior review (A0).")
