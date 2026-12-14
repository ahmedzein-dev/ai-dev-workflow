"""Decision-aware plan gates and staleness (F5.3.1, F5.3.2): ADR citations in plans, the validity of a cited ADR,
the dependent-approval checks used by `approval_status`, the staleness report and the amendment delta.

Read-only: nothing here writes a record, and every read or verification error makes a decision or approval invalid
or is reported as unavailable, never as current. Approval coverage is read only through
`generic_approvals.status` and the P-B derived display in `core/decisions.py`; this module composes the two.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

from aidw.constants import SLUG_RE
from aidw.core import baseline as requirement_baseline
from aidw.core import decisions
from aidw.core import generic_approvals as approvals
from aidw.core import trace
from aidw.errors import DecisionsRefused, WorkflowError
from aidw.infra.text import read_text, sha256_text
from aidw.records.engineering import identifier, identity, parse_json, read_markdown
from aidw.records.markdown import Doc
from aidw.store.engineering import EngineeringStore
from aidw.store.config import task_dir
from aidw.store.engineering_io import decode, read
from aidw.store.state import list_tasks, load_state

MAX_CITED = 64
MAX_IDS = 64
MAX_PROBLEMS = 64
RECEIPTS = ".ai-dev-workflow/engineering/approval-receipts/"
RECEIPT_NAME = re.compile(r"[0-9a-f]{64}\.json\Z")
# Anything that looks like an ADR ID (OD-1, conservative): any letter case, not preceded by an ASCII letter or digit
# (so `_ADR-0007_` counts), an optional separator (hyphen, underscore, space, tab, Unicode hyphens and dashes, minus sign,
# no-break and narrow spaces, fullwidth hyphen-minus) and decimal digits of any script. Only `ADR-` followed by at
# least four ASCII digits, exactly as the store names the record, is canonical; every other match is a problem.
SEPARATORS = "-_ \t\u00a0\u2007\u202f\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe63\uff0d"
ADR_LIKE = re.compile(r"(?<![A-Za-z0-9])(ADR)([" + re.escape(SEPARATORS) + r"]?)(\d+)(?!\d)", re.IGNORECASE)
# Invisible format characters removed before the NFKC view is scanned (zero-width space, non-joiner and joiner,
# left-to-right and right-to-left marks, word joiner, byte order mark, soft hyphen). NFKC also folds full-width
# letters and digits and the thin and ideographic spaces. The view only finds problems; citations come from the raw
# text alone, so normalization never turns a non-canonical token into a citation.
INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u200e\u200f\u2060\ufeff\u00ad"))
BASELINE_KEYS = ("baseline_scope", "baseline_version", "baseline_manifest_sha256")
LEGACY = "plan approval predates decision binding; renew the plan approval"
UNVERIFIABLE = "bound requirement baseline cannot be verified"
UNAVAILABLE = "unavailable: prior snapshot cannot be verified"
RETAINED = "no text change; evidence retained"
INVALID_STATUSES = ("rejected", "deferred", "superseded", "needs-re-evaluation")


# ------------------------------------------------------------------------------------------------ citations (FR-1)

def _canonical(digits: str) -> Optional[str]:
    """The canonical ID for these digits (of any script), or None when they name no valid record number."""
    if len(digits) > 9 or int(digits) == 0:
        return None
    return identifier("ADR", int(digits))


def _normalized(text: str) -> str:
    return unicodedata.normalize("NFKC", text.translate(INVISIBLE))


def _problem(token: str, folded: bool) -> str:
    match = ADR_LIKE.fullmatch(token)
    canonical = _canonical(match.group(3)) if match else None
    shown = "".join(c if c.isprintable() else "?" for c in token)
    if folded:
        return (f"'{shown}' looks like an ADR ID once invisible or compatibility characters are normalized but is "
                f"not canonical; write {canonical} in plain ASCII." if canonical else
                f"'{shown}' looks like an ADR ID once invisible or compatibility characters are normalized but "
                "names no valid record number.")
    return (f"'{shown}' looks like an ADR ID but is not canonical; write {canonical}." if canonical else
            f"'{shown}' looks like an ADR ID but names no valid record number.")


def citations(text: str) -> tuple[list[str], list[str]]:
    """(distinct canonical ADR IDs in order of first appearance, problems for ADR-like tokens that are not canonical).

    Every canonical ID in the raw text is a citation; `ADR-7` or `ADR-00007` is a problem naming `ADR-0007`. A token
    that appears only in the normalized view (invisible characters removed, NFKC) is always a problem, even when it
    reads as a canonical ID there: the view's tokens are compared, as a multiset, with the normalized raw tokens."""
    ids: list[str] = []
    bad: list[tuple[str, bool]] = []
    raw = [match.group(0) for match in ADR_LIKE.finditer(text)]
    for token in raw:
        canonical = _canonical(ADR_LIKE.fullmatch(token).group(3))  # type: ignore[union-attr]
        if canonical is not None and token == canonical:
            if canonical not in ids:
                ids.append(canonical)
        elif (token, False) not in bad:
            bad.append((token, False))
    if not text.isascii():  # NFKC and the removal leave ASCII text unchanged
        accounted = Counter(_normalized(token) for token in raw)
        for match in ADR_LIKE.finditer(_normalized(text)):
            token = match.group(0)
            if accounted[token] > 0:
                accounted[token] -= 1
            elif (token, True) not in bad:
                bad.append((token, True))
    problems = [_problem(token, folded) for token, folded in bad[:MAX_PROBLEMS]]
    if len(bad) > MAX_PROBLEMS:
        problems.append(f"{len(bad) - MAX_PROBLEMS} more non-canonical ADR-like tokens.")
    if len(ids) > MAX_CITED:
        problems.append(f"The plan cites {len(ids)} distinct ADRs; at most {MAX_CITED} distinct ADRs may be cited.")
    return ids, problems


# ------------------------------------------------------------------------------------------------- shared reads

def _lists_none_of(value: Any, scope: str, wanted: Optional[set[str]]) -> bool:
    """True when the unverified receipt content plainly lists none of the wanted decisions in its latest version, so
    `generic_approvals.status` need not verify it for them. Anything unexpected returns False (it is verified)."""
    if wanted is None or scope == decisions.POLICY_SCOPE:
        return False
    history = value.get("history") if isinstance(value, dict) else None
    if not isinstance(history, list) or not history or not isinstance(history[-1], dict):
        return False
    members = history[-1].get("members")
    if not isinstance(members, list) or not all(isinstance(m, dict) for m in members):
        return False
    return not any(m.get("target") in wanted for m in members)


def scan_receipts(repo: Path, wanted: Optional[set[str]] = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(verified status with history of every receipt scope, unavailable receipts). An unavailable entry names its
    scope when the file names one (`scope` is None otherwise) and whether its history itself verified. With
    `wanted` (decision targets), a well-formed receipt whose latest version lists none of them and that is not the
    delegation policy is skipped: it cannot make those decisions approved, and skipping it bounds the work."""
    try:
        names = sorted(n for n in os.listdir(repo / RECEIPTS) if RECEIPT_NAME.fullmatch(n))
    except FileNotFoundError:
        return [], []
    except OSError:
        return [], [{"scope": None, "file": RECEIPTS, "verified": False}]
    results: list[dict[str, Any]] = []
    unavailable: list[dict[str, Any]] = []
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
            unavailable.append({"scope": None, "file": name, "verified": False})
            continue
        if _lists_none_of(value, scope, wanted):
            continue
        status = approvals.status_for_workspace(repo, scope, history=True)
        if status["status"] == "unavailable":
            unavailable.append({"scope": scope, "file": name, "verified": "history" in status})
        results.append(status)
    return results, unavailable


class Context:
    """Lazy, cached reads shared by every check of one call: ADRs, receipts, the delegation policy and the records
    an ADR basis names. The caller has already resolved the workspace. Building it reads nothing."""

    def __init__(self, repo: Path, ids: Optional[Sequence[str]] = None) -> None:
        self.repo = repo
        # The ADRs this call asks about; None reads every receipt (the staleness report).
        self.wanted = None if ids is None else {"decision:" + adr for adr in ids}
        self.store = EngineeringStore.for_workspace(repo)
        self._adrs: Any = None
        self._receipts: Any = None
        self._index: Any = None

    def adrs(self) -> Optional[dict[str, dict[str, Any]]]:
        """ADRs by ID, or None when the ADR family cannot be read."""
        if self._adrs is None:
            try:
                self._adrs = {r["id"]: r for r in self.store.list_records("ADR")}
            except (WorkflowError, OSError, UnicodeError):
                self._adrs = False
        return None if self._adrs is False else self._adrs

    def receipts(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        if self._receipts is None:
            try:
                self._receipts = scan_receipts(self.repo, self.wanted)
            except (WorkflowError, OSError, UnicodeError):
                self._receipts = ([], [{"scope": None, "file": RECEIPTS, "verified": False}])
        return self._receipts

    def index(self) -> tuple[dict[str, dict[str, Any]], list[str]]:
        if self._index is None:
            self._index = decisions.basis_index(self.store)
        return self._index

    def policy_status(self) -> str:
        """The delegation policy scope status from the scanned receipts: current, stale, draft or unavailable."""
        results, unavailable = self.receipts()
        if any(u["scope"] in (None, decisions.POLICY_SCOPE) and not u["verified"] for u in unavailable):
            return "unavailable"
        for item in results:
            if item["scope"] == decisions.POLICY_SCOPE:
                return str(item["status"])
        return "draft"

    def policy_exists(self) -> bool:
        try:
            return read(self.repo, decisions.POLICY) is not None
        except (WorkflowError, OSError):
            return False


# -------------------------------------------------------------------------------------- decision validity (FR-2)

def _possibly_covered(adr_id: str, unavailable: Sequence[Mapping[str, Any]]) -> bool:
    """An unverifiable receipt may cover the ADR unless its scope is known and names other targets only."""
    for entry in unavailable:
        if entry["verified"]:
            continue
        scope = entry["scope"]
        if scope is None or scope.startswith("set:") or scope == "single:decision:" + adr_id:
            return True
    return False


def _covering(record: Mapping[str, Any], results: Sequence[Mapping[str, Any]]) -> Optional[tuple[str, int]]:
    target = "decision:" + record["id"]
    found = []
    for item in results:
        history = item.get("history") or []
        if history and any(m["target"] == target and m["revision"] == record["revision"]
                           for m in history[-1]["members"]):
            latest = history[-1]
            try:
                recorded = datetime.fromisoformat(str(latest["at"]).replace("Z", "+00:00"))
                if recorded.tzinfo is None:
                    continue
            except (TypeError, ValueError):
                continue
            found.append((recorded.astimezone(timezone.utc), int(latest["version"]), str(item["scope"])))
    if not found:
        return None
    _, version, scope = max(found)
    return scope, version


def _delegation_holds(fields: Mapping[str, Any]) -> bool:
    """The delegation record states why no D-023 test applies, names none, and no conflict is open."""
    reason = fields.get("class_reason")
    if not isinstance(reason, dict) or reason.get("tests") != [] or not decisions._text(reason.get("reason")):
        return False
    conflicts = fields.get("conflicts")
    return not (isinstance(conflicts, list) and any(isinstance(c, dict) and c.get("status", "open") == "open"
                                                    for c in conflicts))


def validity(ctx: Context, adr_id: str) -> dict[str, Any]:
    """Whether one ADR is valid for a plan: `status` valid or invalid and exactly one `reason`; with the revision,
    class and, for a consequential ADR, the receipt scope and version that cover it. Never writes."""
    result: dict[str, Any] = {"id": adr_id, "status": "invalid", "reason": "record missing or unreadable",
                              "revision": None, "class": None}
    adrs = ctx.adrs()
    record = adrs.get(adr_id) if adrs else None
    if record is None:
        return result
    fields = record["fields"]
    result["revision"] = record["revision"]
    stored = fields.get("status") or "draft"
    if stored in INVALID_STATUSES:
        result["reason"] = f"status {stored}"
        return result
    changes = decisions.basis_changes(fields, ctx.index())
    stale = "needs re-evaluation: " + decisions.describe_changes(changes) if changes else None
    if fields.get("class") == "delegated" and _delegation_holds(fields):
        result["class"] = "delegated"
        if not decisions.listing_current(record):
            result["reason"] = "delegated decision not listed at a gate"
        elif not ctx.policy_exists() or ctx.policy_status() != "current":
            result["reason"] = "delegation policy not current"
        elif stale:
            result["reason"] = stale
        else:
            result.update(status="valid", reason="delegated, listed at a gate under the current policy")
        return result
    # Delegation alone never makes an ADR valid where a D-023 test or an open conflict applies.
    result["class"] = "consequential"
    results, unavailable = ctx.receipts()
    if _possibly_covered(adr_id, unavailable):
        result["reason"] = "receipt could not be verified"
        return result
    shown = decisions.receipt_display(record, results)
    if shown == "changed since approval":
        result["reason"] = "changed since approval"
    elif shown != "approved":
        result["reason"] = "not approved"
    elif stale:
        result["reason"] = stale
    else:
        covering = _covering(record, results)
        if covering is None:  # defensive: approved display always has a covering receipt
            result["reason"] = "receipt could not be verified"
            return result
        result.update(status="valid", reason="approved and current", scope=covering[0], version=covering[1])
    return result


def adr_validity(repo: Path, adr_id: str) -> dict[str, Any]:
    return validity(Context(EngineeringStore(repo).repo, [adr_id]), adr_id)


def binding(entry: Mapping[str, Any]) -> dict[str, Any]:
    """The plan approval `decisions` entry for one valid ADR."""
    bound = {"id": entry["id"], "revision": entry["revision"], "class": entry["class"]}
    if entry["class"] == "consequential":
        bound.update(scope=entry["scope"], version=entry["version"])
    return bound


def next_step(entry: Mapping[str, Any]) -> str:
    """The command that repairs one invalid ADR, by reason."""
    adr = entry["id"]
    reason = str(entry["reason"])
    review = f"`engineering-approvals review single:decision:{adr}` and approve it with the owner's words"
    if entry.get("class") == "delegated" and reason.startswith("needs re-evaluation"):
        return (f"`decisions reevaluate {adr} --expect-revision {entry['revision']} --reason \"<why it still "
                f"holds>\"`, then `decisions present single:decision:{adr} --at-gate` at the next gate so the owner can veto it")
    if reason.startswith("needs re-evaluation"):
        return (f"`decisions reevaluate {adr} --expect-revision {entry['revision']} --reason \"<why it still "
                f"holds>\"`, then {review}")
    if reason in ("not approved", "changed since approval"):
        return review
    if reason == "status needs-re-evaluation":
        return f"`decisions status {adr} proposed --revision <revision>`, then {review}"
    if reason.startswith("status "):
        return "remove the citation or cite the decision that replaces it"
    if reason == "delegated decision not listed at a gate":
        return f"`decisions present single:decision:{adr} --at-gate` at the next gate so the owner can veto it"
    if reason == "delegation policy not current":
        return f"`engineering-approvals review {decisions.POLICY_SCOPE}` and the owner's approval"
    if reason == "receipt could not be verified":
        return "`staleness` names the unavailable receipt; restore it from version control"
    return f"`decisions show {adr}`; repair the record or remove the citation"


# ---------------------------------------------------------------------------------- plan approval binding (FR-3)

def plan_decisions(repo: Path, text: str) -> tuple[list[dict[str, Any]], list[str]]:
    """(validity of every cited ADR, mandatory citation problems) for plan-check. Nothing is read without a
    citation, and nothing beyond the citation limit."""
    ids, problems = citations(text)
    if not ids or len(ids) > MAX_CITED:
        return [], problems
    ctx = Context(repo, ids)
    entries = []
    for adr_id in ids:
        entry = validity(ctx, adr_id)
        adrs = ctx.adrs()
        if adrs is not None and adr_id not in adrs:
            problems.append(f"{adr_id} is cited but has no record.")
        entries.append({"id": adr_id, "status": entry["status"], "reason": entry["reason"]})
    return entries, problems


def plan_binding(repo: Path, text: str) -> list[dict[str, Any]]:
    """The plan approval binding: one entry per cited ADR. Refuses, naming each invalid ADR, its reason and the next
    command, unless every cited ADR is valid."""
    ids, problems = citations(text)
    if problems:
        raise WorkflowError("The plan is not ready for approval: " + " ".join(problems))
    if not ids:
        return []
    ctx = Context(repo, ids)
    entries = [validity(ctx, adr_id) for adr_id in ids]
    invalid = [e for e in entries if e["status"] != "valid"]
    if invalid:
        lines = [f"- {e['id']}: {e['reason']}. Next: {next_step(e)}." for e in invalid]
        raise DecisionsRefused("The plan cites decisions that are not approved and current; nothing was recorded "
                               "and the stage is unchanged. Approve the decisions (one decision-set message) before "
                               "or with the plan:\n" + "\n".join(lines))
    return [binding(e) for e in entries]


# ------------------------------------------------------------------------------- dependent plan validity (FR-6)

def plan_problem(repo: Path, state: Mapping[str, Any], record: Mapping[str, Any], snapshot: str,
                 ctx: Optional[Context] = None) -> Optional[str]:
    """Why an approved plan of an active task lost validity through its cited decisions, or None."""
    if state.get("status") == "closed":
        return None
    slug = state["id"]
    renewal = (f"move the task back with `stage {slug} PLAN_APPROVAL --reason \"<why>\"` and renew the plan approval "
               f"with the owner's words (`approve {slug} plan --evidence \"<their words>\"`)")
    bound = record.get("decisions")
    if bound is None:
        if citations(snapshot)[0]:
            return f"The approved plan v{record.get('version')}: {LEGACY}; {renewal}."
        return None
    if not isinstance(bound, list) or len(bound) > MAX_CITED:
        return f"The plan approval's decision binding cannot be read; {renewal}."
    if any(not isinstance(entry, dict) or not isinstance(entry.get("id"), str)
           or not isinstance(entry.get("revision"), str) for entry in bound):
        return f"The plan approval's decision binding cannot be read; {renewal}."
    # The binding must name exactly the decisions the frozen snapshot cites; anything else (an edit between the
    # binding and the snapshot, or a hand-edited record) is never read as valid.
    cited, problems = citations(snapshot)
    ids = [entry["id"] for entry in bound]
    if problems or set(cited) != set(ids) or len(set(ids)) != len(ids):
        unbound = [adr for adr in cited if adr not in ids]
        extra = sorted(set(ids) - set(cited), key=_order)
        detail = "; ".join(part for part in (
            "cited but not bound: " + ", ".join(cap(unbound)) if unbound else "",
            "bound but not cited: " + ", ".join(cap(extra)) if extra else "",
            "the snapshot has ADR citation problems" if problems else "") if part) or "duplicate binding entries"
        return (f"The approved plan v{record.get('version')} binds decisions that differ from those its snapshot "
                f"cites ({detail}); {renewal}.")
    if not bound:
        return None
    ctx = ctx or Context(repo, [entry["id"] for entry in bound])
    found = []
    for entry in bound:
        current = validity(ctx, entry["id"])
        if current["revision"] is not None and current["revision"] != entry["revision"]:
            reason = "changed since plan approval" + ("" if current["status"] == "valid" else
                                                      "; " + current["reason"])
        elif current["status"] != "valid":
            reason = current["reason"]
        else:
            continue
        found.append((entry["id"], reason, current))
    if not found:
        return None
    named = "; ".join(f"{adr} ({reason})" for adr, reason, _ in found)
    reevaluate = [c for _, _, c in found if str(c["reason"]).startswith("needs re-evaluation")]
    first = ("approve each decision again (first `" + "`, `".join(
        f"decisions reevaluate {c['id']} --expect-revision {c['revision']} --reason \"<why>\"" for c in reevaluate)
        + "` because its basis changed)") if reevaluate else "approve each decision again"
    return (f"The approved plan v{record.get('version')} depends on decisions that changed or are not valid: "
            f"{named}. Renewal: {first}, then {renewal}, which binds the current revisions (`amendment {slug} plan` "
            "shows the delta).")


# ------------------------------------------------------------------------------- spec re-check (FR-7, OD-6)

def _mapped(records: Sequence[Mapping[str, Any]], task: str) -> dict[str, str]:
    pattern = re.compile(r"spec:%s#FR-[0-9]+(?![0-9])" % re.escape(task))
    return {r["id"]: decisions.content_digest(r) for r in records
            if r.get("family") == "REQ" and isinstance(r["fields"].get("source"), str)
            and pattern.search(r["fields"]["source"])}


def spec_recheck(repo: Path, task: str, record: Mapping[str, Any]) -> Optional[dict[str, Any]]:
    """None when the spec approval carries no baseline binding; otherwise `valid`, the mapped REQ `changes`
    (ID and changed, added or removed), `reason` when not valid, and `bound`/`latest` baseline versions."""
    if not all(key in record for key in BASELINE_KEYS):
        return None
    version = record["baseline_version"]
    result: dict[str, Any] = {"valid": False, "changes": [], "bound": version, "latest": None,
                              "scope": record["baseline_scope"]}
    try:
        status = approvals.status_for_workspace(repo, str(record["baseline_scope"]), history=True)
        history = status.get("history")
        if status.get("scope") != requirement_baseline.SCOPE or not history or type(version) is not int:
            raise WorkflowError(UNVERIFIABLE)
        entry = next((h for h in history if h["version"] == version), None)
        if entry is None or entry["manifest_sha256"] != record["baseline_manifest_sha256"] \
                or len(entry["members"]) != 1:
            raise WorkflowError(UNVERIFIABLE)
        text = entry["members"][0]["snapshot"].replace("\r\n", "\n")
        prior = _mapped(read_markdown(text) if text else [], task)
        result["latest"] = history[-1]["version"]
    except (WorkflowError, OSError, UnicodeError, KeyError, TypeError, ValueError):
        result["reason"] = UNVERIFIABLE
        return result
    try:
        current = _mapped(EngineeringStore.for_workspace(repo).list_records("REQ"), task)
    except (WorkflowError, OSError, UnicodeError):
        result["reason"] = "requirement records cannot be read"
        return result
    changes = []
    for rid in sorted(set(prior) | set(current), key=lambda value: identity(value)[1]):
        if rid not in current:
            changes.append((rid, "removed"))
        elif rid not in prior:
            changes.append((rid, "added"))
        elif prior[rid] != current[rid]:
            changes.append((rid, "changed"))
    result["changes"] = changes
    if changes:
        result["reason"] = "mapped requirements changed: " + "; ".join(
            ", ".join(rid for rid, k in changes if k == kind) + " " + kind
            for kind in ("changed", "added", "removed") if any(k == kind for _, k in changes))
        return result
    result["valid"] = True
    return result


def spec_problem(repo: Path, state: Mapping[str, Any], record: Mapping[str, Any]) -> Optional[str]:
    """Why an approved spec of an active task lost validity through its bound requirement baseline, or None."""
    if state.get("status") == "closed":
        return None
    result = spec_recheck(repo, state["id"], record)
    if result is None or result["valid"]:
        return None
    slug = state["id"]
    return (f"The approved spec v{record.get('version')} is not valid: {result['reason']} (requirement baseline "
            f"v{result['bound']}). Renewal: approve the requirement baseline again "
            f"(`{requirement_baseline.REVIEW}`), move the task back with `stage {slug} SPEC_APPROVAL --reason "
            f"\"<why>\"` and renew the spec approval with the owner's words.")


# --------------------------------------------------------------------------------------- staleness report (FR-8)

def _decision_entries(ctx: Context, unavailable: list[dict[str, Any]]) -> list[dict[str, Any]]:
    adrs = ctx.adrs()
    if adrs is None:
        unavailable.append({"family": "ADR"})
        return []
    records, unreadable = ctx.index()
    unavailable.extend({"family": family} for family in unreadable)
    referenced: Optional[dict[str, Any]] = None
    rows = []
    for adr_id in sorted(adrs, key=lambda value: identity(value)[1]):
        record = adrs[adr_id]
        changes = decisions.basis_changes(record["fields"], (records, unreadable))
        if not decisions.needs_reevaluation(record, changes):
            continue
        if referenced is None:
            try:
                referenced = {row["id"]: row["incoming"] for row in trace.index_for_store(ctx.store)["records"]}
            except (WorkflowError, OSError, UnicodeError):
                referenced = {}
        others = {ref: [edge["id"] for edge in referenced.get(ref, [])
                        if edge["id"].startswith("ADR-") and edge["id"] != adr_id]
                  for ref, _ in changes}
        commands = ([decisions.reevaluate_command(record)] if changes else
                    [f"decisions status {adr_id} proposed --revision {record['revision']}"])
        if record["fields"].get("class") == "delegated" and _delegation_holds(record["fields"]):
            commands.append(f"decisions present single:decision:{adr_id} --at-gate (at the next gate, for the owner's veto)")
        else:
            commands.append(f"engineering-approvals review single:decision:{adr_id}")
        rows.append({"id": adr_id, "changed": [{"id": ref, "state": what} for ref, what in changes],
                     "stored_status": record["fields"].get("status"), "other_adrs_referencing": others,
                     "next": commands})
    return rows


def report(repo: Path, task: Optional[str] = None) -> dict[str, Any]:
    """Read-only staleness report: ADRs needing re-evaluation, active tasks whose spec or plan lost validity under
    FR-6 or FR-7, advanced baselines without a mapped change, and unavailable inputs. Records nothing."""
    if task is not None and not SLUG_RE.fullmatch(task):
        raise WorkflowError("Task names use lowercase letters, digits and hyphens.")
    ctx = Context(repo)
    unavailable: list[dict[str, Any]] = []
    adr_rows = _decision_entries(ctx, unavailable)
    tasks, baselines = [], []
    try:
        slugs: list[str] = list_tasks(repo)
    except (WorkflowError, OSError):
        # Fail closed: the task list is reported unavailable, never as "nothing is stale".
        unavailable.append({"tasks": "task list cannot be read"})
        slugs = [task] if task is not None else []
    if task is not None:
        if task not in slugs:
            raise WorkflowError(f"Task '{task}' does not exist.")
        slugs = [task]
    for slug in sorted(slugs):
        try:
            state = load_state(repo, slug)
        except (WorkflowError, OSError, ValueError):
            unavailable.append({"task": slug})
            continue
        if state.get("status") == "closed":
            continue
        approvals_ = state.get("approvals") or {}
        spec = approvals_.get("spec")
        if spec:
            result = spec_recheck(repo, slug, spec)
            if result is not None and not result["valid"]:
                tasks.append({"task": slug, "document": "spec", "reason": spec_problem(repo, state, spec),
                              "next": [requirement_baseline.REVIEW, f"stage {slug} SPEC_APPROVAL --reason \"<why>\"",
                                       f"approve {slug} spec --evidence \"<the owner's words>\""]})
                if result["reason"] == UNVERIFIABLE:
                    unavailable.append({"scope": result["scope"], "task": slug})
            elif result is not None and isinstance(result["latest"], int) and result["latest"] > result["bound"]:
                baselines.append({"task": slug, "from": result["bound"], "to": result["latest"],
                                  "message": f"baseline advanced from version {result['bound']} to "
                                             f"{result['latest']}; no requirement mapped to this task changed"})
        plan = approvals_.get("plan")
        if plan:
            try:
                snapshot = read_text(task_dir(repo, slug) / plan["snapshot"])
                if sha256_text(snapshot) != plan["sha256"]:
                    raise WorkflowError("snapshot changed")
            except (WorkflowError, OSError, KeyError, TypeError):
                unavailable.append({"task": slug, "document": "plan snapshot"})
                continue
            # Same receipt filtering as the gate (`approval_status`), so the report and the gate never disagree.
            problem = plan_problem(repo, state, plan, snapshot)
            if problem:
                commands = [c for row in adr_rows for c in row["next"]
                            if any(e.get("id") == row["id"] for e in plan.get("decisions") or []
                                   if isinstance(e, dict))]
                tasks.append({"task": slug, "document": "plan", "reason": problem,
                              "next": commands + [f"stage {slug} PLAN_APPROVAL --reason \"<why>\"",
                                                  f"approve {slug} plan --evidence \"<the owner's words>\""]})
    for entry in ctx.receipts()[1]:
        if not entry["verified"] or entry["scope"] is not None:
            unavailable.append({"scope": entry["scope"] or "unknown", "receipt": entry["file"]})
    seen: list[dict[str, Any]] = []
    for entry in unavailable:
        if entry not in seen:
            seen.append(entry)
    return {"decisions": adr_rows, "tasks": tasks, "baselines": baselines, "unavailable": seen,
            "task": task, "note": "Report only; nothing was recorded."}


def render_report(result: Mapping[str, Any]) -> list[str]:
    lines = []
    if result["decisions"]:
        lines.append("Decisions that need re-evaluation:")
        for row in result["decisions"]:
            changed = ", ".join(f"{c['id']} {c['state']}" for c in row["changed"]) or "stored status"
            lines.append(f"  {row['id']}: {changed}")
            for ref, others in row["other_adrs_referencing"].items():
                if others:
                    lines.append(f"    {ref} is also referenced by {', '.join(others)}")
            lines += [f"    next: {command}" for command in row["next"]]
    if result["tasks"]:
        lines.append("Approvals that lost validity:")
        for row in result["tasks"]:
            lines.append(f"  {row['task']} {row['document']}: {row['reason']}")
            lines += [f"    next: {command}" for command in row["next"]]
    for row in result["baselines"]:
        lines.append(f"  {row['task']}: {row['message']}")
    for entry in result["unavailable"]:
        lines.append("Unavailable: " + ", ".join(f"{k} {v}" for k, v in entry.items()))
    if not lines:
        lines.append("Nothing is stale: no decision needs re-evaluation and no active approval lost validity.")
    lines.append(result["note"])
    return lines


# ----------------------------------------------------------------------------------------- amendment delta (FR-9)

def _order(item: str) -> tuple[str, int]:
    prefix, _, number = item.partition("-")
    return (prefix, int(number)) if number.isdigit() else (item, 0)


def cap(items: Sequence[str]) -> list[str]:
    items = list(items)
    return items[:MAX_IDS] + ([f"{len(items) - MAX_IDS} more"] if len(items) > MAX_IDS else [])


def _compare(prior: Mapping[str, Any], current: Mapping[str, Any]) -> dict[str, list[str]]:
    return {"added": cap(sorted((k for k in current if k not in prior), key=_order)),
            "removed": cap(sorted((k for k in prior if k not in current), key=_order)),
            "changed": cap(sorted((k for k in current if k in prior and prior[k] != current[k]), key=_order))}


def _items(text: str, prefix: str) -> dict[str, str]:
    return {ident: " ".join(body.split()) for ident, _, _, body in Doc(text).items.get(prefix, [])}


def amendment_delta(*, document: str, version: int, prior_text: str, current_text: str, same_bytes: bool,
                    prior_items: Sequence[tuple[str, str]] = (), current_items: Sequence[tuple[str, str]] = (),
                    prior_decisions: Optional[Mapping[str, Optional[str]]] = None,
                    current_decisions: Optional[Mapping[str, Optional[str]]] = None,
                    evidence: Optional[Mapping[str, list[str]]] = None) -> dict[str, Any]:
    """What renewing an approved document changes: steps, verification items (acceptance-matrix rows), FR IDs, cited
    ADRs, and the evidence the existing renewal archives and resets. IDs only, at most 64 per list."""
    prior_decisions = prior_decisions or {}
    current_decisions = current_decisions or {}
    rebound = [adr for adr in current_decisions if adr in prior_decisions
               and (prior_decisions[adr] is None or prior_decisions[adr] != current_decisions[adr])]
    return {
        "document": document, "from_version": version,
        "steps": _compare(_items(prior_text, "S"), _items(current_text, "S")),
        "verification_items": _compare(dict(prior_items), dict(current_items)),
        "requirements": _compare(_items(prior_text, "FR"), _items(current_text, "FR")),
        "decisions": {"added": cap(sorted((a for a in current_decisions if a not in prior_decisions), key=_order)),
                      "removed": cap(sorted((a for a in prior_decisions if a not in current_decisions), key=_order)),
                      "rebound": cap(sorted(rebound, key=_order))},
        "evidence": RETAINED if same_bytes else {"archived_and_reset": True,
                                                 **{k: cap(v) for k, v in (evidence or {}).items()}},
    }


def render_delta(delta: Optional[Mapping[str, Any]]) -> list[str]:
    if delta is None:
        return []
    if "unavailable" in delta:
        return [f"Amendment delta: {delta['unavailable']}"]

    def joined(values: Sequence[str]) -> str:
        return ", ".join(values) or "none"

    lines = [f"Amendment delta against the approved {delta['document']} v{delta['from_version']}:"]
    for key, label in (("steps", "Plan steps"), ("verification_items", "Verification items"),
                       ("requirements", "FR IDs")):
        part = delta[key]
        if any(part.values()):
            lines.append(f"  {label}: added {joined(part['added'])}; removed {joined(part['removed'])}; "
                         f"changed {joined(part['changed'])}")
    part = delta["decisions"]
    if any(part.values()):
        lines.append(f"  Decisions: added {joined(part['added'])}; removed {joined(part['removed'])}; "
                     f"bound to another revision {joined(part['rebound'])}")
    evidence = delta["evidence"]
    if isinstance(evidence, str):
        lines.append(f"  Evidence: {evidence}")
    else:
        lines.append("  Evidence archived and reset by this renewal (not carried over): steps "
                     f"{joined(evidence.get('steps', []))}; checks {joined(evidence.get('checks', []))}; matrix rows "
                     f"{joined(evidence.get('matrix', []))}")
    return lines
