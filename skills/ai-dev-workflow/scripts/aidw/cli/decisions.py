"""Decision records (ADRs): typed edits, lifecycle, delegation, one-screen presentation and receipt counts."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Optional, Sequence

from aidw.cli.commands import repo_arg
from aidw.core import decisions
from aidw.core import generic_approvals as approvals
from aidw.errors import WorkflowError
from aidw.records.engineering import parse_json
from aidw.store.engineering import EngineeringStore
from aidw.store.engineering_io import decode, read

RECEIPTS = ".ai-dev-workflow/engineering/approval-receipts/"
RECEIPT_NAME = re.compile(r"[0-9a-f]{64}\.json\Z")
MAX_INPUT = 256 * 1024
FLAGS = ("title", "problem", "slug", "tradeoffs", "impact", "reversibility", "consequences", "only_one_reason",
         "reconsider_when")


def receipt_statuses(repo: Path) -> tuple[list[dict[str, Any]], int]:
    """Verified status, with history, of every receipt scope; files that cannot be verified are counted."""
    try:
        names = sorted(n for n in os.listdir(repo / RECEIPTS) if RECEIPT_NAME.fullmatch(n))
    except FileNotFoundError:
        return [], 0
    except OSError:
        return [], 1
    results, unreadable = [], 0
    for name in names:
        try:
            raw = read(repo, RECEIPTS + name)
            value = parse_json(decode(raw)) if raw is not None else None
            named = value.get("scope") if isinstance(value, dict) else None
            if not isinstance(named, str):
                raise WorkflowError("Receipt has no scope.")
            scope = approvals._scope(named)
            if approvals._relative(scope) != RECEIPTS + name:
                raise WorkflowError("Receipt scope does not match its file.")
        except (WorkflowError, OSError, UnicodeError):
            unreadable += 1
            continue
        status = approvals.status(repo, scope, history=True)
        if status["status"] == "unavailable":
            unreadable += 1
        results.append(status)
    return results, unreadable


def _decision_scope(scope: str) -> bool:
    return scope.startswith("set:") or scope.startswith("single:decision:")


def policy_state(repo: Path) -> dict[str, Any]:
    return {"exists": read(repo, decisions.POLICY) is not None,
            "status": approvals.status(repo, decisions.POLICY_SCOPE)["status"]}


def presentation(repo: Path, scope: str, targets: Sequence[str] = (), *,
                 record: bool = False) -> tuple[str, list[str]]:
    """The one-screen summary for a decision scope; with `record`, delegated decisions listed are marked."""
    scope = approvals._scope(scope)
    receipts, unreadable = receipt_statuses(repo)
    if scope.startswith("set:") and not targets:
        latest = next((r.get("history") or [] for r in receipts if r["scope"] == scope), [])
        targets = [m["target"] for m in latest[-1]["members"]] if latest else []
        if not targets:
            raise WorkflowError("Name the decision set members with --target decision:ADR-ID.")
    members = [t[len("decision:"):] for t in approvals._members(scope, targets) if t.startswith("decision:")]
    if not members:
        raise WorkflowError("Decision presentation needs a set:ID or single:decision:ADR-ID scope.")
    store = EngineeringStore(repo)
    adrs = {r["id"]: r for r in store.list_records("ADR")}
    missing = [m for m in members if m not in adrs]
    if missing:
        raise WorkflowError("Decision not found: " + ", ".join(missing) + ".")
    try:
        requirements = {r["id"]: r for r in store.list_records("REQ")}
    except WorkflowError:
        requirements = {}
    decision_receipts = [r for r in receipts if _decision_scope(r["scope"])]
    delegated = decisions.awaiting_veto(adrs.values())
    text = decisions.presentation(scope, [adrs[m] for m in members], decisions.eligibility(store, members),
                                  requirements, decision_receipts, delegated,
                                  decisions.interactions(decision_receipts, unreadable))
    listed = decisions.mark_listed(store, decisions.shown_for_veto(delegated), scope) if record else []
    return text, listed


def _changes(args: argparse.Namespace) -> dict[str, Any]:
    changes: dict[str, Any] = {}
    if args.file:
        if args.file == "-":
            data = sys.stdin.read(MAX_INPUT + 1)
        else:
            with open(args.file, encoding="utf-8") as handle:
                data = handle.read(MAX_INPUT + 1)
        if len(data) > MAX_INPUT:
            raise WorkflowError("The ADR field file exceeds 256 KiB.")
        changes = parse_json(data)
        if not isinstance(changes, dict):
            raise WorkflowError("The ADR field file must hold one JSON object.")
    for key in FLAGS:
        value = getattr(args, key, None)
        if value is not None:
            if key in changes:
                raise WorkflowError(f"Field {key} is given both as a flag and in the file.")
            changes[key] = value
    return changes


def _summary(record: dict[str, Any], receipts: list[dict[str, Any]]) -> dict[str, Any]:
    shown = decisions.view(record, receipts)
    fields = shown["fields"]
    return {"id": shown["id"], "title": fields.get("title"), "status": fields.get("status"),
            "display_status": shown["display_status"], "class": fields.get("class"),
            "unresolved": shown["unresolved"], "unknown_fields": shown["unknown_fields"],
            "revision": shown["revision"]}


def run(args: argparse.Namespace) -> int:
    repo = Path(repo_arg(args))
    store = EngineeringStore(repo)
    action = args.action
    result: object
    if action == "create":
        result = decisions.write(store, _changes(args))
    elif action == "edit":
        result = decisions.write(store, _changes(args), record_id=args.id, revision=args.revision)
    elif action == "status":
        result = decisions.set_status(store, args.id, args.revision, args.status, reason=args.reason,
                                      evidence=args.evidence, superseded_by=args.superseded_by)
    elif action == "classify":
        policy = policy_state(store.repo) if args.cls == "delegated" else None
        result = decisions.classify(store, args.id, args.revision, args.cls, tests=args.test or [],
                                    reason=args.reason, policy=policy)
    elif action == "delegate":
        result = decisions.delegate(store, args.id, args.revision, args.reason, policy_state(store.repo))
    elif action == "list":
        receipts, unreadable = receipt_statuses(store.repo)
        result = {"decisions": [_summary(r, receipts) for r in store.list_records("ADR")],
                  "legacy_task_decisions": decisions.legacy_entries(store.repo),
                  "unreadable_receipts": unreadable}
    elif action == "show":
        receipts, unreadable = receipt_statuses(store.repo)
        result = decisions.view(store.read(args.id), receipts, details=args.details)
        if unreadable:
            result["receipts"] = f"{unreadable} receipt(s) unavailable"
    elif action == "present":
        text, listed = presentation(store.repo, args.scope, args.target, record=True)
        if not getattr(args, "json", False):
            print(text)
            return 0
        result = {"presentation": text, "listed_for_veto": listed}
    elif action == "interactions":
        receipts, unreadable = receipt_statuses(store.repo)
        result = decisions.interactions([r for r in receipts if _decision_scope(r["scope"])], unreadable)
    else:
        result = decisions.policy_init(store)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


def _flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--file", help="JSON object with typed ADR fields; - reads standard input.")
    for key in FLAGS:
        parser.add_argument("--" + key.replace("_", "-"))


def register(sub: Any, common: argparse.ArgumentParser) -> None:
    commands = sub.add_parser("decisions", parents=[common],
                              help="Record, classify, present and count decision records (ADRs).")
    actions = commands.add_subparsers(dest="action", required=True)
    create = actions.add_parser("create", help="Create a draft ADR from typed fields.")
    _flags(create)
    edit = actions.add_parser("edit", help="Edit typed ADR fields at the expected revision.")
    edit.add_argument("id")
    edit.add_argument("--revision", required=True)
    _flags(edit)
    status = actions.add_parser("status", help="Move an ADR through its lifecycle; approved is never recorded.")
    status.add_argument("id")
    status.add_argument("status", help="One of: " + ", ".join(decisions.STATUSES) + ".")
    status.add_argument("--revision", required=True)
    status.add_argument("--reason")
    status.add_argument("--evidence", help="The owner's own words (required for rejected and deferred).")
    status.add_argument("--superseded-by", help="The ADR that supersedes this one.")
    classify = actions.add_parser("classify", help="Classify an ADR against the D-023 tests.")
    classify.add_argument("id")
    classify.add_argument("--revision", required=True)
    classify.add_argument("--class", dest="cls", choices=decisions.CLASSES, required=True)
    classify.add_argument("--test", action="append", choices=decisions.TESTS, help="A D-023 test that applies.")
    classify.add_argument("--reason")
    delegate = actions.add_parser("delegate", help="Record a delegated decision under the approved policy.")
    delegate.add_argument("id")
    delegate.add_argument("--revision", required=True)
    delegate.add_argument("--reason", required=True, help="Why no D-023 consequential test applies.")
    actions.add_parser("list", help="ADRs with derived approval display, and legacy task decisions.")
    show = actions.add_parser("show", help="One ADR; --details gives alternatives, criteria, claims and numbers.")
    show.add_argument("id")
    show.add_argument("--details", action="store_true")
    present = actions.add_parser("present", help="One-screen summary of a decision scope.")
    present.add_argument("scope", help="set:ID or single:decision:ADR-ID")
    present.add_argument("--target", action="append", default=[], help="Repeat decision:ADR-ID set members.")
    actions.add_parser("interactions", help="Confirmed decision approvals counted from receipts.")
    policy = actions.add_parser("policy", help="Write the delegation policy template.")
    policy.add_argument("policy_action", choices=("init",))
    for parser in actions.choices.values():
        parser.set_defaults(func=run)


def presentation_for_review(repo: Path, scope: str, targets: Sequence[str]) -> Optional[str]:
    """Read-only summary for `engineering-approvals review` of decision scopes; nothing is recorded."""
    if not any(t.startswith("decision:") for t in targets):
        return None
    return presentation(repo, scope, targets)[0]
