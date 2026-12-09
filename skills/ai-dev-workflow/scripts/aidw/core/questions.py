"""Typed operations over the authoritative Q records."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Optional

from aidw.adapters.safe_manifest import read_manifest, valid_relative_path
from aidw.constants import STAGES
from aidw.errors import WorkflowError
from aidw.infra.secrets import assert_no_secrets
from aidw.records.engineering import identity
from aidw.store.engineering import EngineeringStore

KINDS = ("requirement", "preference", "constraint", "assumption", "decision")
IMPACTS = ("low", "medium", "high")
DISPOSITIONS = {"answer": "answered", "derive": "derived", "assume": "assumed", "defer": "deferred"}
APPROVAL_GATES = ("SPEC_APPROVAL", "PLAN_APPROVAL")
# Qualitative budget per resolved depth: which impacts are shown for the next gate.
BUDGET = {"L0": ("high",), "L1": ("high", "medium"), "L2": ("high", "medium"), "L3": IMPACTS}
OWNERS = ("designer", "backend", "product", "qa", "devops", "security", "other")
DISCOVERY_L1 = ("purpose", "impact", "behavior", "verification")


def _status(record: dict[str, Any]) -> str:
    return record["fields"].get("status") or "open"


def _norm(text: Any) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(text or "").lower()))


def revision_of(store: EngineeringStore, record_id: str) -> Optional[str]:
    """Digest of this record's own content; the store revision covers a whole shared file."""
    try:
        record = store.read(record_id)
    except WorkflowError:
        return None
    content = {"fields": record["fields"], "refs": record["refs"], "body": record["body"],
               "diagram": record.get("diagram")}
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=True).encode("utf-8")).hexdigest()


def revisions_for(store: EngineeringStore, records: list[dict[str, Any]]) -> dict[str, Optional[str]]:
    """Current revision of every record referenced by a question or its recorded basis."""
    ids: set[str] = set()
    for record in records:
        ids.update(record.get("refs") or [])
        ids.update((record["fields"].get("disposition") or {}).get("basis", {}))
    return {item: revision_of(store, item) for item in sorted(ids)}


def changed_refs(record: dict[str, Any], revisions: dict[str, Optional[str]]) -> list[str]:
    """Referenced records whose revision differs from the basis recorded at disposition."""
    basis = (record["fields"].get("disposition") or {}).get("basis") or {}
    return sorted(item for item, seen in basis.items() if revisions.get(item) != seen)


def _closed(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Settled records, leaving out those a later settled re-ask explicitly supersedes."""
    closed = [r for r in records if _status(r) != "open"]
    superseded = {item for r in closed for item in (r["fields"].get("supersedes") or [])}
    return [r for r in closed if r["id"] not in superseded]


def ask(store: EngineeringStore, key: str, text: str, kind: str, rationale: str,
        impact: str, gate: str, *, refs: Optional[list[str]] = None,
        because: Optional[str] = None) -> dict[str, Any]:
    if kind not in KINDS or impact not in IMPACTS or gate not in STAGES or not rationale.strip():
        raise WorkflowError("Provide a question type, rationale, impact and existing needed-by gate.")
    refs = list(dict.fromkeys(refs or []))
    for item in refs + ([because] if because else []):
        identity(item)
    existing = list_questions(store)
    matches = [r for r in _closed(existing)
               if r["fields"].get("key") == key or _norm(r["fields"].get("text")) == _norm(text)]
    if matches:
        revisions = revisions_for(store, matches)
        explained = [r for r in matches if because and because in changed_refs(r, revisions)]
        if not explained:
            raise WorkflowError("This key or text was already settled. Ask again only with --because naming "
                                "a record that changed since it was settled (see `questions check`).")
        # The new question keeps every dependency of the one it replaces, so later changes still trigger a re-ask.
        for old in explained:
            refs += [item for item in (old.get("refs") or []) if item not in refs]
        if because and because not in refs:
            refs.append(because)
        supersedes = [r["id"] for r in explained]
    else:
        supersedes = []
    fields: dict[str, Any] = {"key": key, "text": text, "type": kind, "why": rationale,
                              "impact": impact, "needed_by": gate, "status": "open"}
    if because:
        fields["because"] = because
    if supersedes:
        fields["supersedes"] = supersedes
    return store.create("Q", fields, refs=refs or None)


def dispose(store: EngineeringStore, record_id: str, revision: str, action: str,
            text: str, source: str) -> dict[str, Any]:
    if identity(record_id)[0] != "Q" or action not in DISPOSITIONS:
        raise WorkflowError("Use a Q record and a supported question disposition.")
    if not text.strip() or not source.strip():
        raise WorkflowError("Provide a disposition and its source or basis.")
    if action == "derive":
        path, _, line = source.rpartition(":")
        if not valid_relative_path(path) or not re.fullmatch(r"[1-9][0-9]{0,8}", line):
            raise WorkflowError("A derived answer requires a repository-relative file:line reference.")
        content = read_manifest(store.repo, path, errors="strict")
        if content is None or len(content.splitlines()) < int(line):
            raise WorkflowError("The derived source line is unavailable; supply an inspected source.")
    record = store.read(record_id)
    fields = dict(record["fields"])
    disposition: dict[str, Any] = {"text": text, "source": source}
    basis = {item: revision_of(store, item) for item in record["refs"]}
    if basis:
        disposition["basis"] = basis
    fields.update(status=DISPOSITIONS[action], disposition=disposition)
    return store.update(record_id, revision, fields, refs=record["refs"], body=record["body"])


def list_questions(store: EngineeringStore) -> list[dict[str, Any]]:
    result = store.list_records("Q")
    for row in result:
        for field in ("type", "why", "impact", "needed_by", "status", "disposition"):
            row["fields"].setdefault(field, None)
    return result


def _gate_limit(stage: Optional[str]) -> Optional[int]:
    """Index of the task's next approval gate, or None when every open question counts."""
    if stage not in STAGES:
        return None
    for gate in APPROVAL_GATES:
        if STAGES.index(gate) >= STAGES.index(stage):
            return STAGES.index(gate)
    return None


def next_questions(records: list[dict[str, Any]], revisions: dict[str, Optional[str]], *,
                   stage: Optional[str] = None, depth: Optional[str] = None,
                   show_all: bool = False) -> dict[str, Any]:
    """Open questions needed by the next approval gate, highest impact first, grouped by gate."""
    limit = _gate_limit(stage)
    closed: dict[str, list[dict[str, Any]]] = {}
    for record in _closed(records):
        closed.setdefault(record["fields"].get("key"), []).append(record)
    settled = {key for key, rows in closed.items() if any(not changed_refs(r, revisions) for r in rows)}
    budget = BUDGET.get(depth or "L1", BUDGET["L1"]) if stage in STAGES else IMPACTS
    shown: list[dict[str, Any]] = []
    hidden: list[dict[str, Any]] = []
    later: list[dict[str, Any]] = []

    def entry(record: dict[str, Any], reason: Optional[str] = None) -> dict[str, Any]:
        fields = record["fields"]
        row = {"id": record["id"], "key": fields.get("key"), "text": fields.get("text"),
               "impact": fields.get("impact") or "medium", "needed_by": fields.get("needed_by"),
               "why": fields.get("why")}
        if reason:
            row["reask"] = reason
        return row

    candidates: list[tuple[dict[str, Any], Optional[str]]] = [(r, None) for r in records if _status(r) == "open" and r["fields"].get("key") not in settled]
    for key, rows in closed.items():
        changed = [item for r in rows for item in changed_refs(r, revisions)]
        if changed and key not in settled and not any(_status(r) == "open" and r["fields"].get("key") == key
                                                       for r in records):
            candidates.append((rows[0], "changed: " + ", ".join(sorted(set(changed)))))
    for record, reason in candidates:
        fields = record["fields"]
        gate = fields.get("needed_by")
        row = entry(record, reason)
        if limit is not None and gate in STAGES and STAGES.index(gate) > limit:
            later.append(row)
        elif (fields.get("impact") or "medium") in budget or reason:
            shown.append(row)
        else:
            hidden.append(row)
    rank = {name: index for index, name in enumerate(reversed(IMPACTS))}

    def order(row: dict[str, Any]) -> tuple:
        gate = row["needed_by"]
        return (rank.get(row["impact"], 9), STAGES.index(gate) if gate in STAGES else 99, str(row["key"]))

    shown.sort(key=order)
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in shown:
        groups.setdefault(str(row["needed_by"]), []).append(row)
    result: dict[str, Any] = {
        "next_gate": STAGES[limit] if limit is not None else None,
        "depth": depth or ("L1" if stage in STAGES else None),
        "groups": [{"needed_by": gate, "questions": groups[gate]}
                   for gate in sorted(groups, key=lambda g: STAGES.index(g) if g in STAGES else 99)],
        "hidden_by_budget": len(hidden), "needed_later": len(later)}
    if show_all:
        result["hidden"] = sorted(hidden, key=order)
        result["later"] = sorted(later, key=order)
    return result


def check(records: list[dict[str, Any]], revisions: dict[str, Optional[str]]) -> dict[str, Any]:
    """Report contradictions, re-ask triggers, repeated and derivable questions. Writes nothing."""
    closed = _closed(records)
    by_key: dict[str, list[dict[str, Any]]] = {}
    for record in closed:
        by_key.setdefault(record["fields"].get("key"), []).append(record)
    contradictions = []
    for key, rows in sorted(by_key.items(), key=lambda item: str(item[0])):
        views = {(r["fields"].get("status"), _norm((r["fields"].get("disposition") or {}).get("text")))
                 for r in rows}
        if len(views) > 1:
            contradictions.append({"key": key, "records": [r["id"] for r in rows]})
    reask = [{"id": r["id"], "key": r["fields"].get("key"), "changed": changed_refs(r, revisions)}
             for r in closed if changed_refs(r, revisions)]
    repeated, derivable = [], []
    for record in records:
        if _status(record) != "open":
            continue
        fields = record["fields"]
        for old in closed:
            same = (old["fields"].get("key") == fields.get("key")
                    or _norm(old["fields"].get("text")) == _norm(fields.get("text")))
            if not same:
                continue
            if _status(old) == "derived":
                derivable.append({"id": record["id"], "key": fields.get("key"), "derived_in": old["id"]})
            elif not changed_refs(old, revisions):
                repeated.append({"id": record["id"], "key": fields.get("key"), "settled_in": old["id"]})
            break
    return {"contradictions": contradictions, "reask": reask, "repeated": repeated, "derivable": derivable,
            "clean": not (contradictions or reask or repeated or derivable)}


def unknown(store: EngineeringStore, record_id: str, revision: str, owner: str,
            options: list[tuple[str, str]], recommendation: str) -> dict[str, Any]:
    if identity(record_id)[0] != "Q" or owner not in OWNERS:
        raise WorkflowError("Use a Q record and a supported owner: " + ", ".join(OWNERS) + ".")
    record = store.read(record_id)
    if _status(record) != "open":
        raise WorkflowError("Only an open question can be forwarded as an unknown.")
    if not options or not recommendation.strip():
        raise WorkflowError("Provide at least one option with its effect and a recommendation.")
    for label, effect in options:
        if not label.strip() or not effect.strip():
            raise WorkflowError("Each option needs a label and an effect.")
        assert_no_secrets(label, "option")
        assert_no_secrets(effect, "option effect")
    assert_no_secrets(recommendation, "recommendation")
    fields = dict(record["fields"])
    fields["unknown"] = {"owner": owner, "recommendation": recommendation.strip(),
                         "options": [{"label": a.strip(), "effect": b.strip()} for a, b in options]}
    updated = store.update(record_id, revision, fields, refs=record["refs"], body=record["body"])
    return {"record": updated, "message": unknown_message(updated)}


def unknown_message(record: dict[str, Any]) -> str:
    fields = record["fields"]
    info = fields["unknown"]
    lines = [f"To: {info['owner']}", "",
             f"Context: question {record['id']} ({fields.get('key')}) is needed by "
             f"{fields.get('needed_by') or 'an unspecified gate'}.",
             f"Missing: {fields.get('text')}",
             f"Why it matters: {fields.get('why') or 'no rationale recorded'} "
             f"(impact: {fields.get('impact') or 'not recorded'}).", "", "Options:"]
    lines += [f"  {i}. {o['label']} - effect: {o['effect']}" for i, o in enumerate(info["options"], 1)]
    lines += ["", f"Recommendation: {info['recommendation']}", "",
              "Until you answer, the question stays open; the team can assume or defer it."]
    return "\n".join(lines)


def discover(repo: Any, state: dict[str, Any], records: list[dict[str, Any]]) -> dict[str, Any]:
    """Propose profile topics not yet in the ledger, scaled by the task's resolved depth."""
    from aidw.core.profile_activation import confirmed_profiles
    from aidw.profiles import inspect_profiles
    level = state.get("depth", {}).get("resolved")
    if not level:
        raise WorkflowError("Resolve the task depth first (`depth <task> --experience ...`).")
    fallback = None
    try:
        profiles = list(confirmed_profiles(repo))
    except WorkflowError as exc:
        profiles, fallback = [], str(exc)
    if not profiles:
        profiles = [p for p in inspect_profiles(repo).profiles if p.id == "generic"]
        fallback = fallback or "No confirmed profile selection; using the generic profile."
    topics: dict[str, dict[str, Any]] = {}
    for profile in sorted(profiles, key=lambda p: p.id):
        for topic, data in profile.data["topics"].items():
            row = topics.setdefault(topic, {"question": data["question"], "reason": data["reason"], "profiles": []})
            row["profiles"].append(profile.id)
    asked = {r["fields"].get("key") for r in records}
    asked_text = {_norm(r["fields"].get("text")) for r in records}
    wanted = [] if level == "L0" else [t for t in sorted(topics)
                                       if level in ("L2", "L3") or t in DISCOVERY_L1]
    na = set((state.get("depth", {}).get("topics_na") or {}))
    proposals = [{"key": t, "text": topics[t]["question"], "why": topics[t]["reason"],
                  "profiles": topics[t]["profiles"], "core": t in DISCOVERY_L1} for t in wanted
                 if t not in asked and t not in na and _norm(topics[t]["question"]) not in asked_text]
    return {"depth": level, "profiles": [p.id for p in profiles], "fallback": fallback, "proposals": proposals}
