"""Decision records (ADRs): typed edits, lifecycle, delegation, one-screen presentation and receipt counts."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

from aidw.cli.commands import repo_arg
from aidw.core import decisions
from aidw.core import generic_approvals as approvals
from aidw.core import staleness
from aidw.errors import WorkflowError
from aidw.records.engineering import parse_json, read_markdown
from aidw.store.engineering import EngineeringStore
from aidw.store.engineering_io import read

RECEIPTS = staleness.RECEIPTS
RECEIPT_NAME = staleness.RECEIPT_NAME
MAX_INPUT = 256 * 1024
FLAGS = ("title", "problem", "slug", "tradeoffs", "impact", "reversibility", "consequences", "only_one_reason",
         "reconsider_when")


def receipt_statuses(repo: Path) -> tuple[list[dict[str, Any]], int]:
    """Verified status, with history, of every receipt scope; files that cannot be verified are counted."""
    results, unavailable = staleness.scan_receipts(repo)
    return results, len(unavailable)


def _decision_scope(scope: str) -> bool:
    return scope.startswith("set:") or scope.startswith("single:decision:")


def policy_state(repo: Path) -> dict[str, Any]:
    return {"exists": read(repo, decisions.POLICY) is not None,
            "status": approvals.status(repo, decisions.POLICY_SCOPE)["status"]}


def presentation(store: EngineeringStore, scope: str, targets: Sequence[str] = (), *,
                 capture_veto: bool = False,
                 reviewed_members: Sequence[Mapping[str, str]] = ()) -> tuple[str, list[Mapping[str, Any]]]:
    """Return text and, for the terminal gate path, the exact records shown for veto."""
    scope = approvals._scope(scope)
    receipts, unreadable = receipt_statuses(store.repo)
    if scope.startswith("set:") and not targets:
        latest = next((r.get("history") or [] for r in receipts if r["scope"] == scope), [])
        targets = [m["target"] for m in latest[-1]["members"]] if latest else []
        if not targets:
            raise WorkflowError("Name the decision set members with --target decision:ADR-ID.")
    members = [t[len("decision:"):] for t in approvals._members(scope, targets) if t.startswith("decision:")]
    if not members:
        raise WorkflowError("Decision presentation needs a set:ID or single:decision:ADR-ID scope.")
    records, bad_decisions = store.decision_presentation_records()
    adrs = {r["id"]: r for r in records}
    for member in reviewed_members:
        target = member["target"]
        if target.startswith("decision:"):
            captured = read_markdown(member["snapshot"].replace("\r\n", "\n"))
            if len(captured) != 1 or "decision:" + captured[0]["id"] != target:
                raise WorkflowError("The reviewed decision could not be rendered safely.")
            adrs[captured[0]["id"]] = {**captured[0], "revision": member["revision"]}
    missing = [m for m in members if m not in adrs]
    if missing:
        raise WorkflowError("Decision not found: " + ", ".join(missing) + ".")
    try:
        requirements = {r["id"]: r for r in store.list_records("REQ")}
    except WorkflowError:
        requirements = {}
    decision_receipts = [r for r in receipts if _decision_scope(r["scope"])]
    delegated = decisions.awaiting_veto(adrs.values())
    text = decisions.presentation(scope, [adrs[m] for m in members], decisions.eligibility(store, members, adrs=adrs),
                                  requirements, decision_receipts, delegated,
                                  decisions.interactions(decision_receipts, unreadable),
                                  basis=decisions.basis_index(store))
    if bad_decisions:
        text += f"\n{bad_decisions} unrelated decision record(s) could not be read."
    listed = decisions.shown_for_veto(delegated) if capture_veto else []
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


def _summary(record: dict[str, Any], receipts: list[dict[str, Any]],
             index: Optional[tuple[Any, Any]] = None) -> dict[str, Any]:
    shown = decisions.view(record, receipts, index=index)
    fields = shown["fields"]
    result = {"id": shown["id"], "title": fields.get("title"), "status": fields.get("status"),
              "display_status": shown["display_status"], "class": fields.get("class"),
              "unresolved": shown["unresolved"], "unknown_fields": shown["unknown_fields"],
              "revision": shown["revision"]}
    for receipt in receipts:
        history = receipt.get("history") or []
        if history and any(member["target"] == "decision:" + record["id"] and
                           member["revision"] == record["revision"] for member in history[-1]["members"]):
            result.setdefault("approval_channels", [])
            channel = history[-1]["channel"]
            if channel not in result["approval_channels"]:
                result["approval_channels"].append(channel)
    if "reevaluation" in shown:
        result["reevaluation"] = shown["reevaluation"]
    return result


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
        result = decisions.classify(store, args.id, args.revision, args.cls, tests=args.test or [],
                                    reason=args.reason)
    elif action == "delegate":
        result = decisions.delegate(store, args.id, args.revision, args.reason)
    elif action == "reevaluate":
        result = decisions.reevaluate(store, args.id, args.revision, args.reason)
    elif action == "list":
        receipts, unreadable = receipt_statuses(store.repo)
        index = decisions.basis_index(store)
        result = {"decisions": [_summary(r, receipts, index) for r in store.list_records("ADR")],
                  "legacy_task_decisions": decisions.legacy_entries(store.repo),
                  "unreadable_receipts": unreadable}
    elif action == "show":
        receipts, unreadable = receipt_statuses(store.repo)
        result = decisions.view(store.read(args.id), receipts, details=args.details,
                                index=decisions.basis_index(store))
        if unreadable:
            result["receipts"] = f"{unreadable} receipt(s) unavailable"
    elif action == "present":
        text, offered = presentation(store, args.scope, args.target, capture_veto=args.at_gate)
        listed: list[str] = []
        if args.at_gate:
            if getattr(args, "json", False) or not (sys.stdin.isatty() and sys.stdout.isatty()):
                raise WorkflowError("Recording a gate listing requires an interactive terminal.")
            print(text)
            if offered and input("Type listed to record the displayed veto list: ") == "listed":
                decisions.mark_listed(store, offered, approvals._scope(args.scope))
            return 0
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
    reevaluate = actions.add_parser("reevaluate", help="Record the current digest of every record the ADR names "
                                                       "after a change to one of them.")
    reevaluate.add_argument("id")
    reevaluate.add_argument("--expect-revision", dest="revision", required=True)
    reevaluate.add_argument("--reason", required=True, help="Why the decision still holds, or what changed in it.")
    actions.add_parser("list", help="ADRs with derived approval display, and legacy task decisions.")
    show = actions.add_parser("show", help="One ADR; --details gives alternatives, criteria, claims and numbers.")
    show.add_argument("id")
    show.add_argument("--details", action="store_true")
    present = actions.add_parser("present", help="One-screen summary of a decision scope.")
    present.add_argument("scope", help="set:ID or single:decision:ADR-ID")
    present.add_argument("--target", action="append", default=[], help="Repeat decision:ADR-ID set members.")
    present.add_argument("--at-gate", action="store_true", help="Record a displayed veto list in an interactive terminal.")
    actions.add_parser("interactions", help="Confirmed decision approvals counted from receipts.")
    policy = actions.add_parser("policy", help="Write the delegation policy template.")
    policy.add_argument("policy_action", choices=("init",))
    for parser in actions.choices.values():
        parser.set_defaults(func=run)


def presentation_for_review(review: approvals.Review) -> Optional[str]:
    """Render decision members from the exact on-screen approval snapshot."""
    targets = [member["target"] for member in review.members]
    if not any(target.startswith("decision:") for target in targets):
        return None
    return presentation(EngineeringStore.for_workspace(review.workspace), review.scope, targets,
                        reviewed_members=review.members)[0]
