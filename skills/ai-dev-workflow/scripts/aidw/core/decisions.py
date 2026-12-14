"""Typed ADR records: lifecycle, classification, conflicts, approval eligibility and presentation.

Approval state is never stored. It is derived from receipt data that callers pass in, so this module does not
import the approvals module (the approvals module imports this one for its eligibility check).
"""
from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence

from aidw.errors import WorkflowError
from aidw.infra.text import now_iso
from aidw.records.engineering import identity, json_bytes
from aidw.store.config import record_template
from aidw.store.engineering import EngineeringStore
from aidw.store.engineering_io import read, replace
from aidw.store.state import list_tasks, load_state

FIELDS = ("title", "problem", "slug", "status", "class", "class_reason", "requirements", "alternatives",
          "only_one_reason", "criteria", "tradeoffs", "impact", "reversibility", "recommendation", "consequences",
          "claims", "numbers", "conflicts", "reconsider_when")
# Written only by the engine: status changes, delegation listing, conflict revisions and the decision basis.
ENGINE_FIELDS = ("status_reason", "status_evidence", "superseded_by", "listed_at_gate", "basis", "reevaluations")
# Engine-owned basis fields (F5.3.2): a client can never supply them.
OWNED = ("basis", "reevaluations")
REEVALUATE = 'decisions reevaluate {id} --expect-revision {revision} --reason "<why the decision still holds>"'
# Typed fields that only `decisions status`, `classify` and `delegate` may change.
COMMAND_FIELDS = ("status", "class", "class_reason")
TEXT_FIELDS = ("title", "problem", "only_one_reason", "tradeoffs", "impact", "reversibility", "consequences",
               "reconsider_when")
REQUIRED_FOR_APPROVAL = ("title", "problem", "alternatives", "tradeoffs", "impact", "reversibility",
                         "recommendation", "consequences")
STATUSES = ("draft", "proposed", "under-discussion", "rejected", "deferred", "superseded", "needs-re-evaluation")
TRANSITIONS = {
    "draft": ("proposed", "under-discussion", "rejected", "deferred"),
    "proposed": ("under-discussion", "rejected", "deferred"),
    "under-discussion": ("proposed", "rejected", "deferred"),
    "deferred": ("proposed",),
    "needs-re-evaluation": ("proposed",),
    "superseded": (),
    "rejected": (),
}
EXPLICIT = ("needs-re-evaluation", "superseded")
CLASSES = ("consequential", "delegated")
TESTS = ("hard-to-reverse", "crosses-components", "affects-data", "security", "cost", "public-contract",
         "conflicts-with-requirement", "profile-marked")
CLAIM_TYPES = ("fact", "assumption", "estimate", "recommendation", "unknown")
SOURCED = ("fact", "estimate", "assumption")
OPEN_CLAIMS = ("unknown", "estimate", "assumption")
ALTERNATIVE_KEYS = ("name", "advantages", "disadvantages", "cost", "complexity", "risk")
NUMBER_KEYS = ("value", "unit", "source", "assumptions")
CONFLICT_KEYS = ("requirement", "description", "recorded_revision", "status", "resolution_kind", "resolution")
RESOLUTIONS = ("decision-changed", "requirement-changed")
REQUIREMENT_FAMILIES = ("REQ", "CON", "ASM")
POLICY = ".ai-dev-workflow/engineering/delegation-policy.md"
POLICY_SCOPE = "single:baseline:" + POLICY
MAX_LINES = 40
MAX_WIDTH = 100
HEX = re.compile(r"[0-9a-f]{64}\Z")
NAME = re.compile(r"[a-z][a-z0-9_]{0,39}\Z")
SPIKE = "consider a spike or proof of concept"
DELEGATED_SHOWN = 4


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _names(keys: Iterable[str]) -> str:
    named = sorted(k for k in keys if isinstance(k, str) and NAME.fullmatch(k))
    hidden = len([k for k in keys if not (isinstance(k, str) and NAME.fullmatch(k))])
    return ", ".join(named + ([f"{hidden} unnamed"] if hidden else []))


def _has_controls(value: Any) -> bool:
    if isinstance(value, str):
        return any(not c.isprintable() and c not in "\n\t" for c in value)
    if isinstance(value, list):
        return any(_has_controls(item) for item in value)
    if isinstance(value, dict):
        return any(_has_controls(k) or _has_controls(v) for k, v in value.items())
    return False


def _entries(field: str, value: Any, keys: Sequence[str], required: Sequence[str]) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not value:
        raise WorkflowError(f"ADR field {field} must be a non-empty list of entries.")
    for entry in value:
        if not isinstance(entry, dict) or set(entry) - set(keys):
            raise WorkflowError(f"ADR field {field} has an entry with unknown or missing keys.")
        if any(key not in entry for key in required):
            raise WorkflowError(f"ADR field {field} has an entry with unknown or missing keys.")
    return value


def check_field(field: str, value: Any, fields: Mapping[str, Any]) -> None:
    """Refuse a malformed typed field. Messages name the field and the rule, never the value."""
    if field in TEXT_FIELDS:
        if not _text(value):
            raise WorkflowError(f"ADR field {field} requires non-empty text.")
    elif field == "slug":
        if not isinstance(value, str):
            raise WorkflowError("ADR field slug requires text.")
    elif field == "requirements":
        if not isinstance(value, list) or not value or len(set(map(str, value))) != len(value) \
                or any(not isinstance(ref, str) for ref in value):
            raise WorkflowError("ADR field requirements must be a non-empty list of unique record references.")
        for ref in value:
            if identity(ref)[0] not in REQUIREMENT_FAMILIES:
                raise WorkflowError("ADR field requirements accepts REQ, CON and ASM references only.")
    elif field == "alternatives":
        entries = _entries(field, value, ALTERNATIVE_KEYS, ALTERNATIVE_KEYS)
        if any(not _text(entry[key]) for entry in entries for key in ALTERNATIVE_KEYS):
            raise WorkflowError("ADR field alternatives requires non-empty text for every alternative key.")
        if len(entries) < 2 and not _text(fields.get("only_one_reason")):
            raise WorkflowError("ADR field alternatives needs at least two alternatives, or only_one_reason.")
    elif field == "criteria":
        for entry in _entries(field, value, ("name", "weight", "weight_approval"), ("name",)):
            if not _text(entry["name"]):
                raise WorkflowError("ADR field criteria requires a non-empty name for every criterion.")
            if "weight" in entry and (not _number(entry["weight"]) or entry["weight"] <= 0):
                raise WorkflowError("ADR field criteria accepts only a positive numeric weight.")
            if "weight" in entry and not _text(entry.get("weight_approval")):
                raise WorkflowError("ADR field criteria has a weight without the owner's weight_approval.")
            if "weight_approval" in entry and "weight" not in entry:
                raise WorkflowError("ADR field criteria has a weight_approval without a weight.")
    elif field == "claims":
        for entry in _entries(field, value, ("text", "type", "source", "recommendation_depends"), ("text", "type")):
            if not _text(entry["text"]) or entry["type"] not in CLAIM_TYPES:
                raise WorkflowError("ADR field claims requires text and a type: " + ", ".join(CLAIM_TYPES) + ".")
            if entry["type"] in SOURCED and not _text(entry.get("source")):
                raise WorkflowError("ADR field claims: a fact, estimate or assumption claim needs a source.")
            if "source" in entry and not _text(entry["source"]):
                raise WorkflowError("ADR field claims: a source must be non-empty text.")
            if "recommendation_depends" in entry and not isinstance(entry["recommendation_depends"], bool):
                raise WorkflowError("ADR field claims: recommendation_depends must be true or false.")
    elif field == "numbers":
        for entry in _entries(field, value, NUMBER_KEYS, NUMBER_KEYS):
            if not (_number(entry["value"]) or _text(entry["value"])):
                raise WorkflowError("ADR field numbers requires a value.")
            if not all(_text(entry[key]) for key in ("unit", "source", "assumptions")):
                raise WorkflowError("ADR field numbers requires a unit, a source and assumptions for every number.")
    elif field == "recommendation":
        if not isinstance(value, dict) or set(value) != {"choice", "reasons"} or not _text(value["choice"]) \
                or not isinstance(value["reasons"], list) or not value["reasons"] \
                or any(not _text(reason) for reason in value["reasons"]):
            raise WorkflowError("ADR field recommendation needs a choice and a non-empty list of project-specific reasons.")
    elif field == "conflicts":
        for entry in _entries(field, value, CONFLICT_KEYS, ("requirement", "description")):
            if not isinstance(entry["requirement"], str) or identity(entry["requirement"])[0] != "REQ":
                raise WorkflowError("ADR field conflicts: each conflict names an existing REQ requirement.")
            if not _text(entry["description"]):
                raise WorkflowError("ADR field conflicts requires a non-empty description.")
            status = entry.get("status", "open")
            if status not in ("open", "resolved"):
                raise WorkflowError("ADR field conflicts: a conflict status is open or resolved.")
            if "recorded_revision" in entry and not (isinstance(entry["recorded_revision"], str)
                                                     and HEX.fullmatch(entry["recorded_revision"])):
                raise WorkflowError("ADR field conflicts has an invalid recorded_revision.")
            if status == "resolved" and (entry.get("resolution_kind") not in RESOLUTIONS
                                         or not _text(entry.get("resolution"))):
                raise WorkflowError("ADR field conflicts: a resolved conflict needs a resolution_kind and resolution.")
            if status == "open" and ("resolution_kind" in entry or "resolution" in entry):
                raise WorkflowError("ADR field conflicts: an open conflict has no resolution.")
    elif field == "class":
        if value not in CLASSES:
            raise WorkflowError("ADR field class is consequential or delegated.")
    elif field == "class_reason":
        if not isinstance(value, dict) or set(value) != {"tests", "reason"} or not isinstance(value["tests"], list) \
                or any(test not in TESTS for test in value["tests"]) or len(set(value["tests"])) != len(value["tests"]) \
                or not (value["tests"] or _text(value["reason"])) or not isinstance(value["reason"], str):
            raise WorkflowError("ADR field class_reason names D-023 tests or why none applies.")
    elif field == "status":
        if value not in STATUSES:
            raise WorkflowError("ADR status is not a recorded lifecycle status.")
    elif field in ("status_reason", "status_evidence"):
        if not _text(value):
            raise WorkflowError(f"ADR field {field} requires non-empty text.")
    elif field == "superseded_by":
        if not isinstance(value, str) or identity(value)[0] != "ADR":
            raise WorkflowError("ADR field superseded_by names an ADR.")
    elif field == "listed_at_gate":
        if not isinstance(value, dict) or set(value) not in ({"scope", "at"}, {"scope", "at", "digest"}) or not all(_text(v) for v in value.values()):
            raise WorkflowError("ADR field listed_at_gate records a scope and a time.")
    else:
        raise WorkflowError("Unknown ADR field.")


def requirement_revision(record: Mapping[str, Any]) -> str:
    """Revision of one requirement's content (refs, fields and body), independent of other records in its file."""
    return hashlib.sha256(json_bytes({"refs": record["refs"], "fields": record["fields"],
                                      "body": record["body"]})).hexdigest()


def content_digest(record: Mapping[str, Any]) -> str:
    """SHA-256 of one record's canonical JSON (ID, family, schema, refs, fields and body). It depends on that record
    only, so editing another record in the same file leaves it unchanged (F5.3.2, OD-3)."""
    return hashlib.sha256(json_bytes({key: record[key] for key in ("id", "family", "schema", "refs", "fields",
                                                                   "body")})).hexdigest()


def basis_index(store: EngineeringStore) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """Requirement, constraint and assumption records by ID, and the families that cannot be read (never raises)."""
    records: dict[str, dict[str, Any]] = {}
    unreadable = []
    for family in REQUIREMENT_FAMILIES:
        try:
            rows = store.list_records(family)
        except (WorkflowError, OSError, UnicodeError):
            unreadable.append(family)
            continue
        for row in rows:
            records[row["id"]] = row
    return records, unreadable


def named_records(fields: Mapping[str, Any]) -> list[str]:
    named = fields.get("requirements")
    return [ref for ref in named if isinstance(ref, str)] if isinstance(named, list) else []


def basis_changes(fields: Mapping[str, Any], index: tuple[Mapping[str, Any], Sequence[str]]) -> list[tuple[str, str]]:
    """(record ID, changed | missing | unreadable) for every named record whose recorded digest is absent or differs
    from its current digest. Computed on read; nothing is stored."""
    records, unreadable = index
    basis = fields.get("basis")
    basis = basis if isinstance(basis, dict) else {}
    found = []
    for ref in named_records(fields):
        try:
            family = identity(ref)[0]
        except WorkflowError:
            found.append((ref, "unreadable"))
            continue
        if family in unreadable:
            found.append((ref, "unreadable"))
        elif ref not in records:
            found.append((ref, "missing"))
        elif basis.get(ref) != content_digest(records[ref]):
            found.append((ref, "changed"))
    return found


def describe_changes(changes: Sequence[tuple[str, str]]) -> str:
    """`REQ-3 changed; REQ-4 missing` with the IDs of each kind in recorded order."""
    parts = []
    for kind in ("changed", "missing", "unreadable"):
        ids = [ref for ref, what in changes if what == kind]
        if ids:
            parts.append(", ".join(ids) + " " + kind)
    return "; ".join(parts)


def reevaluate_command(record: Mapping[str, Any]) -> str:
    return REEVALUATE.format(id=record["id"], revision=record["revision"])


def needs_reevaluation(record: Mapping[str, Any], changes: Optional[Sequence[tuple[str, str]]]) -> bool:
    stored = record["fields"].get("status")
    return stored == "needs-re-evaluation" or bool(changes) and stored not in ("rejected", "superseded")


def is_must(priority: Any) -> bool:
    return isinstance(priority, str) and priority.strip().casefold() == "must"


def unresolved(fields: Mapping[str, Any]) -> list[str]:
    missing = [key for key in REQUIRED_FOR_APPROVAL if key not in fields
               and not (key == "alternatives" and "only_one_reason" in fields)]
    return missing + [key for key in ("class",) if key not in fields]


def unknown_fields(fields: Mapping[str, Any]) -> list[str]:
    return sorted(set(fields) - set(FIELDS) - set(ENGINE_FIELDS))


def display_status(record: Mapping[str, Any], approvals: Sequence[Mapping[str, Any]] = (),
                   changes: Optional[Sequence[tuple[str, str]]] = None) -> str:
    """`approved` only while the latest receipt of some scope lists this ADR at its current revision; `needs
    re-evaluation` while a record it rests on changed or its stored status says so (derived, never stored)."""
    if needs_reevaluation(record, changes):
        return "needs re-evaluation"
    return receipt_display(record, approvals)


def receipt_display(record: Mapping[str, Any], approvals: Sequence[Mapping[str, Any]] = ()) -> str:
    """The P-B derived display: what the verified receipts say about the ADR's current bytes."""
    target = "decision:" + record["id"]
    found = set()
    for item in approvals:
        history = item.get("history") or []
        if not history:
            continue
        for member in history[-1]["members"]:
            if member["target"] == target:
                found.add(member["revision"] == record["revision"])
    if True in found:
        return "approved"
    if False in found:
        return "changed since approval"
    status = record["fields"].get("status") or "draft"
    return status if isinstance(status, str) and status in STATUSES else "unrecognised status"


def open_claims(fields: Mapping[str, Any]) -> list[dict[str, Any]]:
    claims = fields.get("claims")
    if not isinstance(claims, list):
        return []
    return [c for c in claims if isinstance(c, dict) and c.get("type") in OPEN_CLAIMS]


def spike_advised(fields: Mapping[str, Any]) -> bool:
    return any(c.get("type") in ("estimate", "unknown") and c.get("recommendation_depends") is True
               for c in open_claims(fields))


def reevaluation(record: Mapping[str, Any], approvals: Sequence[Mapping[str, Any]],
                 changes: Sequence[tuple[str, str]]) -> dict[str, Any]:
    """What a decision view shows while the ADR reads needs re-evaluation."""
    result: dict[str, Any] = {"changed": [{"id": ref, "state": what} for ref, what in changes]}
    if changes:
        result["command"] = reevaluate_command(record)
        result["reason"] = "needs re-evaluation: " + describe_changes(changes)
    else:
        result["reason"] = "stored status needs-re-evaluation"
    if receipt_display(record, approvals) == "approved":
        result["receipt"] = ("The approval receipt still matches the ADR bytes; the records the decision rests on "
                             "changed, so it must be re-evaluated and approved again.")
    return result


def view(record: dict[str, Any], approvals: Sequence[Mapping[str, Any]] = (), *, details: bool = True,
         index: Optional[tuple[Mapping[str, Any], Sequence[str]]] = None) -> dict[str, Any]:
    """One ADR with its derived display. With a basis `index` the display also covers re-evaluation (F5.3.2)."""
    if record.get("family") != "ADR":
        raise WorkflowError("Record belongs to a different engineering family.")
    result = dict(record)
    fields = dict(record["fields"])
    changes = basis_changes(fields, index) if index is not None else None
    result["display_status"] = display_status(record, approvals, changes)
    if result["display_status"] == "needs re-evaluation":
        result["reevaluation"] = reevaluation(record, approvals, changes or [])
    result["unresolved"] = unresolved(fields)
    result["unknown_fields"] = unknown_fields(fields)
    result["open_claims"] = [{"type": c.get("type"), "text": c.get("text")} for c in open_claims(fields)]
    if spike_advised(fields):
        result["advice"] = SPIKE
    if not details:
        for key in ("alternatives", "criteria", "claims", "numbers"):
            if isinstance(fields.get(key), list):
                fields[key] = f"{len(fields[key])} entries; use --details"
    result["fields"] = fields
    return result


def _requirement_index(store: EngineeringStore) -> dict[str, dict[str, Any]]:
    return {r["id"]: r for r in store.list_records("REQ")}


def _merge_conflicts(store: EngineeringStore, old: Any, new: Any) -> list[dict[str, Any]]:
    old = old if isinstance(old, list) else []
    if not isinstance(new, list):
        raise WorkflowError("ADR field conflicts must be a list of entries.")
    if len(new) < len(old):
        raise WorkflowError("Recorded conflicts cannot be removed.")
    requirements = _requirement_index(store)
    result = []
    for index, entry in enumerate(new):
        number = index + 1
        if not isinstance(entry, dict) or set(entry) - set(CONFLICT_KEYS):
            raise WorkflowError(f"Conflict {number} has an invalid structure.")
        if index < len(old):
            prior = old[index]
            if not isinstance(prior, dict):
                raise WorkflowError(f"Stored conflict {number} is malformed; repair the record before editing.")
            if "recorded_revision" in entry and entry["recorded_revision"] != prior.get("recorded_revision"):
                raise WorkflowError("Conflict recorded_revision is set by the engine.")
            candidate = dict(entry)
            if "recorded_revision" in prior:
                candidate["recorded_revision"] = prior["recorded_revision"]
            candidate.setdefault("status", "open")
            if candidate == prior:
                result.append(prior)
                continue
            if prior.get("status", "open") != "open":
                raise WorkflowError(f"Conflict {number} is resolved; it cannot be changed or reopened.")
            if candidate.get("requirement") != prior.get("requirement") \
                    or candidate.get("description") != prior.get("description"):
                raise WorkflowError(f"Conflict {number} keeps its requirement and description.")
            if candidate.get("status") != "resolved":
                raise WorkflowError(f"Conflict {number} can only move from open to resolved.")
            check_field("conflicts", [candidate], {})
            requirement = requirements.get(str(prior.get("requirement")))
            if requirement is None:
                raise WorkflowError(f"Conflict {number} names a missing requirement; it cannot be marked resolved.")
            if candidate["resolution_kind"] == "requirement-changed" \
                    and requirement_revision(requirement) == prior.get("recorded_revision"):
                raise WorkflowError(f"Conflict {number} stays open: the requirement has not changed since the conflict "
                                    "was recorded.")
            result.append(candidate)
        else:
            if "recorded_revision" in entry:
                raise WorkflowError("Conflict recorded_revision is set by the engine.")
            if entry.get("status", "open") != "open" or "resolution_kind" in entry or "resolution" in entry:
                raise WorkflowError(f"Conflict {number} must be recorded open first.")
            check_field("conflicts", [entry], {})
            requirement = requirements.get(entry["requirement"])
            if requirement is None:
                raise WorkflowError(f"Conflict {number} names a missing requirement.")
            result.append({"requirement": entry["requirement"], "description": entry["description"],
                           "status": "open", "recorded_revision": requirement_revision(requirement)})
    return result


def _load(store: EngineeringStore, record_id: str, revision: Optional[str]) -> dict[str, Any]:
    if identity(record_id)[0] != "ADR" or not isinstance(revision, str) or not revision:
        raise WorkflowError("Changing an ADR requires its ID and expected revision.")
    record = store.read(record_id)
    if record["revision"] != revision:
        raise WorkflowError("Engineering record revision changed; reload before updating.")
    return record


def _refuse_controls(fields: Mapping[str, Any]) -> None:
    for key, value in fields.items():
        if _has_controls(value):
            raise WorkflowError("ADR field " + _names([key]) + " contains control or invisible formatting characters.")


def _save(store: EngineeringStore, prior: dict[str, Any], fields: dict[str, Any],
          refs: Optional[list[str]] = None) -> dict[str, Any]:
    _refuse_controls(fields)
    return view(store.update(prior["id"], prior["revision"], fields,
                             refs=prior["refs"] if refs is None else refs, body=prior["body"]))


def write(store: EngineeringStore, changes: dict[str, Any], *, record_id: Optional[str] = None,
          revision: Optional[str] = None) -> dict[str, Any]:
    """Create a draft ADR, or edit one at its expected revision, from typed fields."""
    if not isinstance(changes, dict) or not changes:
        raise WorkflowError("Provide typed ADR fields.")
    owned = set(changes) & set(OWNED)
    if owned:
        raise WorkflowError("ADR fields " + _names(owned) + " are engine-owned: the engine records the basis when "
                            "requirements are set and appends re-evaluations through decisions reevaluate. "
                            "Nothing was stored.")
    unknown = set(changes) - set(FIELDS) - set(ENGINE_FIELDS)
    if unknown:
        raise WorkflowError("Unknown ADR fields refused: " + _names(unknown) + ".")
    managed = set(changes) & (set(ENGINE_FIELDS) | set(COMMAND_FIELDS))
    if managed:
        raise WorkflowError("ADR fields " + _names(managed) + " are set only by the engine or by decisions "
                            "status, classify and delegate.")
    prior = _load(store, record_id, revision) if record_id else None
    if prior is None and any(key not in changes for key in ("title", "problem", "slug")):
        raise WorkflowError("A new ADR needs title, problem and slug.")
    if prior is not None and "slug" in changes and changes["slug"] != prior["fields"].get("slug"):
        raise WorkflowError("An ADR slug cannot change; it names the record file.")
    merged = {**(prior["fields"] if prior else {}), **changes}
    for key, value in changes.items():
        if key != "conflicts":
            check_field(key, value, merged)
    if "only_one_reason" in changes and "alternatives" in merged:
        check_field("alternatives", merged["alternatives"], merged)
    refs = prior["refs"] if prior else []
    if "requirements" in changes:
        named = {}
        for ref in changes["requirements"]:
            try:
                named[ref] = store.read(ref)
            except WorkflowError:
                raise WorkflowError("ADR field requirements names a record that does not exist.") from None
        refs = list(changes["requirements"])
        merged["basis"] = _basis(prior, named)
    if "conflicts" in changes:
        merged["conflicts"] = _merge_conflicts(store, prior["fields"].get("conflicts") if prior else None,
                                               changes["conflicts"])
    if prior is not None:
        if merged.get("class") == "delegated":
            # An edit changes what the owner saw and what the delegation checks covered: the decision must be
            # classified, checked against the policy and listed for veto again before it is delegated.
            merged = {k: v for k, v in merged.items() if k not in ("class", "class_reason", "listed_at_gate")}
        return _save(store, prior, merged, refs)
    _refuse_controls(merged)
    return view(store.create("ADR", merged, refs=refs))


def _basis(prior: Optional[Mapping[str, Any]], named: Mapping[str, Mapping[str, Any]]) -> dict[str, str]:
    """A record newly named gets its current digest, a record no longer named is dropped, and every other entry is
    kept as recorded, so an earlier change to it still needs re-evaluation."""
    fields = prior["fields"] if prior else {}
    before = set(named_records(fields))
    recorded = fields.get("basis")
    old = recorded if isinstance(recorded, dict) else {}
    basis = {}
    for ref, record in named.items():
        if ref in before:
            if ref in old:
                basis[ref] = old[ref]
        else:
            basis[ref] = content_digest(record)
    return basis


def reevaluate(store: EngineeringStore, record_id: str, revision: str, reason: str) -> dict[str, Any]:
    """Record the current digest of every named record and append the re-evaluation to the ADR's history. The ADR's
    bytes change, so an approval of the earlier bytes no longer covers it; a delegated decision is listed again."""
    if not _text(reason) or _has_controls(reason):
        raise WorkflowError("A re-evaluation needs a --reason in plain text.")
    prior = _load(store, record_id, revision)
    fields = dict(prior["fields"])
    index = basis_index(store)
    changes = basis_changes(fields, index)
    if not changes:
        raise WorkflowError("basis is current; nothing to re-evaluate. Nothing was recorded.")
    absent = [ref for ref, what in changes if what != "changed"]
    if absent:
        raise WorkflowError("Re-evaluation needs every named record: " + describe_changes(
            [(ref, what) for ref, what in changes if what != "changed"]) + ". Repair the record family or remove "
            "the record from requirements with decisions edit. Nothing was recorded.")
    records = index[0]
    fields["basis"] = {ref: content_digest(records[ref]) for ref in named_records(fields)}
    recorded = fields.get("reevaluations")
    history = recorded if isinstance(recorded, list) else []
    fields["reevaluations"] = [*history, {"at": now_iso(), "reason": reason.strip(),
                                          "changed": [ref for ref, _ in changes]}]
    fields.pop("listed_at_gate", None)
    return _save(store, prior, fields)


def allowed(current: str, new: str) -> bool:
    if new in TRANSITIONS.get(current, ()):
        return True
    return new in EXPLICIT and new != current and current in STATUSES and current not in ("draft", "rejected")


def set_status(store: EngineeringStore, record_id: str, revision: str, status: str, *,
               reason: Optional[str] = None, evidence: Optional[str] = None,
               superseded_by: Optional[str] = None) -> dict[str, Any]:
    if status == "approved":
        raise WorkflowError("approved is never recorded: it is derived from a current hash-bound approval receipt.")
    if status not in STATUSES:
        raise WorkflowError("Unknown ADR status. Use one of: " + ", ".join(STATUSES) + ".")
    prior = _load(store, record_id, revision)
    current = prior["fields"].get("status") or "draft"
    if not isinstance(current, str) or current not in STATUSES:
        raise WorkflowError("The ADR's stored status is not a recognised lifecycle status.")
    if not allowed(current, status):
        raise WorkflowError(f"An ADR cannot move from {current} to {status}.")
    for value, label in ((reason, "reason"), (evidence, "evidence")):
        if value is not None and not _text(value):
            raise WorkflowError(f"A status {label} must be non-empty text.")
    if status in ("rejected", "deferred") and not (evidence and reason):
        raise WorkflowError(f"Moving an ADR to {status} needs the owner's own words as --evidence and a --reason.")
    if status == "needs-re-evaluation" and not reason:
        raise WorkflowError("Moving an ADR to needs-re-evaluation needs a --reason.")
    if status == "superseded":
        if not superseded_by or identity(superseded_by)[0] != "ADR" or superseded_by == record_id:
            raise WorkflowError("Superseding needs --superseded-by naming another existing ADR.")
        try:
            store.read(superseded_by)
        except WorkflowError:
            raise WorkflowError("Superseding needs --superseded-by naming another existing ADR.") from None
    elif superseded_by is not None:
        raise WorkflowError("--superseded-by applies only to the superseded status.")
    fields = {k: v for k, v in prior["fields"].items() if k not in ("status_reason", "status_evidence", "superseded_by")}
    fields["status"] = status
    for key, value in (("status_reason", reason), ("status_evidence", evidence), ("superseded_by", superseded_by)):
        if value is not None:
            fields[key] = value.strip()
    return _save(store, prior, fields)


def policy_problem(policy: Mapping[str, Any]) -> Optional[str]:
    """Why the delegation policy cannot be used, or None when its baseline approval is current."""
    if not policy.get("exists"):
        return "The delegation policy is missing. Run `decisions policy init` and have the owner approve it."
    state = policy.get("status")
    if state == "current":
        return None
    if state == "stale":
        return "The delegation policy was edited after approval. Have the owner approve the current policy."
    if state == "draft":
        return "The delegation policy is not approved. Have the owner approve it through " + POLICY_SCOPE + "."
    return "The delegation policy approval cannot be verified."


def classify(store: EngineeringStore, record_id: str, revision: str, value: str, *, tests: Sequence[str] = (),
             reason: Optional[str] = None, policy: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
    if value not in CLASSES:
        raise WorkflowError("ADR class is consequential or delegated.")
    tests = list(tests)
    if any(test not in TESTS for test in tests) or len(set(tests)) != len(tests):
        raise WorkflowError("Name D-023 tests from: " + ", ".join(TESTS) + ".")
    if reason is not None and not _text(reason):
        raise WorkflowError("A classification reason must be non-empty text.")
    prior = _load(store, record_id, revision)
    if value == "consequential" and not (tests or reason):
        raise WorkflowError("A consequential classification names the D-023 tests that apply or a reason.")
    if value == "delegated":
        if tests:
            raise WorkflowError("A decision that meets a D-023 consequential test cannot be delegated.")
        if not reason:
            raise WorkflowError("A delegated classification needs a reason why no D-023 test applies.")
        stored = prior["fields"].get("class_reason")
        if isinstance(stored, dict) and stored.get("tests"):
            raise WorkflowError("This ADR is recorded as meeting a D-023 consequential test; it cannot be delegated "
                                "unless it is first reclassified without that test.")
        conflicts = prior["fields"].get("conflicts")
        if isinstance(conflicts, list) and any(isinstance(c, dict) and c.get("status", "open") == "open"
                                               for c in conflicts):
            raise WorkflowError("A decision with an open requirement conflict cannot be delegated.")
        if policy is not None:
            problem = policy_problem(policy)
            if problem:
                raise WorkflowError(problem + " Nothing was recorded.")
    # A new classification is presented again: a delegated decision is listed for veto after each delegation.
    fields = {k: v for k, v in prior["fields"].items() if k != "listed_at_gate"}
    fields["class"] = value
    fields["class_reason"] = {"tests": tests, "reason": (reason or "").strip()}
    if value != "delegated":
        return _save(store, prior, fields)

    from aidw.core import generic_approvals as approvals

    def check_current_policy(_new: bytes, _old: Optional[bytes]) -> None:
        # EngineeringStore.update invokes the guard while holding its store lock.
        raw = read(store.repo, approvals._relative(POLICY_SCOPE))
        receipts = approvals._entries(raw, POLICY_SCOPE)
        members = approvals._members(POLICY_SCOPE, ())
        status = approvals._status_locked(store, POLICY_SCOPE, members, receipts, False)
        problem = policy_problem({"exists": read(store.repo, POLICY) is not None, "status": status["status"]})
        if problem:
            raise WorkflowError(problem + " Nothing was recorded.")

    _refuse_controls(fields)
    return view(store.update(prior["id"], prior["revision"], fields, refs=prior["refs"],
                             body=prior["body"], guard=check_current_policy))


def delegate(store: EngineeringStore, record_id: str, revision: str, reason: str,
             policy: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
    """Record a delegated decision under the current approved policy; its status stays as recorded."""
    return classify(store, record_id, revision, "delegated", reason=reason, policy=policy)


def policy_init(store: EngineeringStore) -> dict[str, Any]:
    """Write the delegation policy from the D-023 template; never overwrite an existing policy."""
    content = record_template("delegation-policy.md").read_bytes().replace(b"\r\n", b"\n")
    with store._locked():
        if read(store.repo, POLICY) is not None:
            raise WorkflowError("The delegation policy already exists; edit it and have the owner approve it.")
        replace(store.repo, POLICY, content, None)
    return {"policy": POLICY, "approval_scope": POLICY_SCOPE, "status": "written; owner approval required"}


def eligibility(store: EngineeringStore, ids: Sequence[str], *,
                adrs: Optional[Mapping[str, dict[str, Any]]] = None) -> dict[str, list[str]]:
    """Per-member problems that block approval. Problems name fields and references only, never values."""
    try:
        if adrs is None:
            adrs = {r["id"]: r for r in store.list_records("ADR")}
    except WorkflowError:
        return {record_id: ["ADR records cannot be read"] for record_id in ids}
    try:
        requirements: Optional[dict[str, dict[str, Any]]] = _requirement_index(store)
    except WorkflowError:
        requirements = None
    index: Optional[tuple[dict[str, dict[str, Any]], list[str]]] = None
    result: dict[str, list[str]] = {}
    for record_id in ids:
        record = adrs.get(record_id)
        if record is None:
            result[record_id] = ["ADR is missing or unreadable"]
            continue
        result[record_id] = _problems(record["fields"], requirements)
        if named_records(record["fields"]):
            index = index or basis_index(store)
            changes = basis_changes(record["fields"], index)
            if changes:
                # F5.3.2: no decision set is approved on an outdated basis.
                result[record_id].append("needs re-evaluation: " + describe_changes(changes))
    return result


def _problems(fields: Mapping[str, Any], requirements: Optional[Mapping[str, dict[str, Any]]]) -> list[str]:
    problems = []
    if unknown_fields(fields):
        problems.append("has unknown fields")
    cls = fields.get("class")
    if cls != "consequential":
        problems.append("classified delegated" if cls == "delegated" else "not classified consequential")
    if fields.get("status") != "proposed":
        problems.append("status is not proposed")
    for key in REQUIRED_FOR_APPROVAL:
        if key == "alternatives" and key not in fields and "only_one_reason" in fields:
            continue
        if key not in fields:
            problems.append("missing alternatives or only_one_reason" if key == "alternatives" else f"missing {key}")
    for key in fields:
        if key in FIELDS and key not in ("status", "class"):
            try:
                check_field(key, fields[key], fields)
            except WorkflowError as exc:
                problems.append(str(exc).rstrip("."))
    conflicts = fields.get("conflicts")
    if isinstance(conflicts, list):
        for number, entry in enumerate(conflicts, 1):
            if not isinstance(entry, dict):
                continue
            ref = entry.get("requirement")
            try:
                valid = isinstance(ref, str) and identity(ref)[0] == "REQ"
            except WorkflowError:
                valid = False
            if not valid:
                problems.append(f"conflict {number} has an invalid requirement reference")
                continue
            requirement = None if requirements is None else requirements.get(str(ref))
            if requirement is None:
                problems.append(f"conflict {number} names missing or unreadable requirement {ref}")
            elif entry.get("status", "open") == "open" and is_must(requirement["fields"].get("priority")):
                problems.append(f"open conflict {number} with must requirement {ref}")
    return problems


def require_eligible(store: EngineeringStore, ids: Sequence[str]) -> None:
    """Refuse the whole scope when any decision member is ineligible; nothing is published."""
    problems = {record_id: items for record_id, items in eligibility(store, ids).items() if items}
    if problems:
        detail = "; ".join(f"{record_id}: {', '.join(items)}" for record_id, items in sorted(problems.items()))
        raise WorkflowError("Decision approval refused for the whole scope; no receipt was published. " + detail + ".")


def presented_digest(record: Mapping[str, Any]) -> str:
    fields = {key: value for key, value in record["fields"].items() if key != "listed_at_gate"}
    return content_digest({**record, "fields": fields})


def listing_current(record: Mapping[str, Any]) -> bool:
    listing = record["fields"].get("listed_at_gate")
    return isinstance(listing, dict) and listing.get("digest") == presented_digest(record)


def awaiting_veto(records: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return [r for r in records if r["fields"].get("class") == "delegated" and not listing_current(r)
            and r["fields"].get("status") not in ("rejected", "superseded")]


def mark_listed(store: EngineeringStore, records: Iterable[Mapping[str, Any]], scope: str) -> list[str]:
    """Record that `decisions present` listed delegated decisions for veto (revision-guarded; repeatable)."""
    listed = []
    for record in records:
        fields = {**record["fields"], "listed_at_gate": {"scope": scope, "at": now_iso(), "digest": presented_digest(record)}}
        store.update(record["id"], record["revision"], fields, refs=record["refs"], body=record["body"])
        listed.append(record["id"])
    return listed


def _clip(text: str, width: int = MAX_WIDTH) -> str:
    body = str(text)
    indent = body[:len(body) - len(body.lstrip(" "))]
    body = indent + "".join(c if c.isprintable() else "?" for c in " ".join(body.split()))
    return body if len(body) <= width else body[:width - 3] + "..."


def _items(label: str, items: Sequence[str]) -> str:
    """One line listing as many items as fit, then how many more exist."""
    if not items:
        return _clip(label + "none recorded")
    line = label
    for index, item in enumerate(items):
        piece = ("; " if index else "") + _clip(str(item), 60)
        rest = len(items) - index - 1
        suffix = f" (+{rest} more, use --details)" if rest else ""
        if len(line) + len(piece) + len(suffix) <= MAX_WIDTH:
            line += piece
            continue
        if index == 0:
            return line + piece[:MAX_WIDTH - len(line) - len(suffix) - 3] + "..." + suffix
        return line + f" (+{len(items) - index} more, use --details)"
    return line


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _risks(fields: Mapping[str, Any], requirements: Mapping[str, Mapping[str, Any]]) -> list[str]:
    risks = []
    for entry in _list(fields.get("conflicts")):
        if isinstance(entry, dict) and entry.get("status", "open") == "open":
            requirement = requirements.get(str(entry.get("requirement")))
            if requirement is not None and not is_must(requirement["fields"].get("priority")):
                risks.append(f"open conflict with {entry['requirement']} (not must)")
        elif isinstance(entry, dict) and entry.get("status") == "resolved":
            risks.append(f"conflict with {entry.get('requirement')} resolved ({entry.get('resolution_kind')})")
    alternatives = _list(fields.get("alternatives"))
    recommendation = _dict(fields.get("recommendation"))
    chosen = [a for a in alternatives if isinstance(a, dict) and a.get("name") == recommendation.get("choice")]
    for alternative in chosen or alternatives:
        if isinstance(alternative, dict) and _text(alternative.get("disadvantages")):
            risks.append(f"{alternative.get('name')}: {alternative['disadvantages']}")
    return risks


def _block(record: Mapping[str, Any], problems: Sequence[str],
           requirements: Mapping[str, Mapping[str, Any]], approvals: Sequence[Mapping[str, Any]],
           changes: Optional[Sequence[tuple[str, str]]] = None) -> list[str]:
    fields = record["fields"]
    recommendation = _dict(fields.get("recommendation"))
    reasons = _list(recommendation.get("reasons"))
    claims = [f"{c.get('type')}: {c.get('text')}" for c in open_claims(fields)]
    shown = display_status(record, approvals, changes)
    if problems:
        after = "not approvable yet: " + ", ".join(problems)
    elif shown == "approved":
        after = "already approved at these bytes; a new approval adds a receipt version"
    else:
        after = "one owner message approves the whole set; status then shows it approved"
    advice = ["    Advice: " + SPIKE + "; it never blocks approval"] if spike_advised(fields) else []
    if changes:
        receipt = "; receipt still matches the ADR bytes" if receipt_display(record, approvals) == "approved" else ""
        advice += [_clip("  Basis changed: " + describe_changes(changes) + receipt),
                   _clip(f"  Re-evaluate: decisions reevaluate {record['id']} --reason TEXT --expect-revision"),
                   "    " + record["revision"]]
    return [
        _clip(f"{record['id']} {fields.get('title', '(untitled)')} [{shown}]"),
        _clip("  Recommendation: " + str(recommendation.get("choice") or "unresolved")),
        _items("  Why: ", [str(r) for r in reasons]),
        _items("  Risks and limits: ", _risks(fields, requirements)),
        _items("    Open claims: ", claims),
        *advice,
        _clip(f"  Approving: binds SHA-256 {record['revision'][:16]}...; edits void it; approves no code or plan"),
        _clip("  Next: " + after),
    ]


def shown_for_veto(delegated: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """The delegated decisions a presentation displays; only these are recorded as listed."""
    return list(delegated[:DELEGATED_SHOWN])


def presentation(scope: str, members: Sequence[Mapping[str, Any]], problems: Mapping[str, Sequence[str]],
                 requirements: Mapping[str, Mapping[str, Any]], approvals: Sequence[Mapping[str, Any]],
                 delegated: Sequence[Mapping[str, Any]], counts: Optional[Mapping[str, Any]] = None,
                 basis: Optional[tuple[Mapping[str, Any], Sequence[str]]] = None) -> str:
    """One-screen summary: at most 40 lines of at most 100 characters."""
    header = [_clip(f"Decision scope {scope}: {len(members)} decision(s); summary first, full snapshots follow.")]
    footer = []
    if delegated:
        footer.append("Delegated decisions awaiting veto (veto: decisions status ID rejected --evidence):")
        shown = shown_for_veto(delegated)
        footer += [_clip(f"  {r['id']} {r['fields'].get('title', '')}") for r in shown]
        if len(delegated) > len(shown):
            footer.append(f"  {len(delegated) - len(shown)} more, use decisions list")
    if counts is not None:
        total = counts.get("total", {})
        footer.append(_clip(f"Approvals measured from receipts: {total.get('confirmed_approvals', 0)} confirmed, "
                            f"{total.get('adrs_covered', 0)} ADRs covered; reviews and turns unavailable."))
    blocks = [_block(r, problems.get(r["id"], ()), requirements, approvals,
                     basis_changes(r["fields"], basis) if basis is not None else None) for r in members]
    body: list[str] = []
    budget = MAX_LINES - len(header) - len(footer)
    for index, block in enumerate(blocks):
        remaining = len(blocks) - index - 1
        reserve = 1 if remaining else 0
        if len(body) + len(block) + reserve > budget:
            body.append(f"{len(blocks) - index} more decision(s), use decisions show ID --details")
            break
        body += block
    lines = header + body + footer
    return "\n".join(line[:MAX_WIDTH] for line in lines[:MAX_LINES])


def interactions(approvals: Sequence[Mapping[str, Any]], unavailable: int = 0) -> dict[str, Any]:
    """Confirmed decision approvals counted from receipt history. Nothing else is measured."""
    scopes = []
    total = {"confirmed_approvals": 0, "adrs_covered": 0}
    for item in approvals:
        history = item.get("history")
        if item.get("status") == "unavailable" or not isinstance(history, list):
            scopes.append({"scope": item.get("scope"), "confirmed_approvals": "unavailable",
                           "adrs_covered": "unavailable"})
            continue
        covered = sum(1 for version in history for m in version["members"] if m["target"].startswith("decision:"))
        scopes.append({"scope": item["scope"], "confirmed_approvals": len(history), "adrs_covered": covered,
                       "receipt": "current" if item.get("status") == "current" else "not current"})
        total["confirmed_approvals"] += len(history)
        total["adrs_covered"] += covered
    return {"measured_from": "receipts", "scopes": scopes, "total": total, "unreadable_receipts": unavailable,
            "reviews": "unavailable", "refusals": "unavailable", "chat_turns": "unavailable",
            "note": "Local counter read from approval receipts; it is not comparable with the F1.7.1 baseline "
                    "and claims no improvement."}


def legacy_entries(repo: Path) -> list[dict[str, Any]]:
    """Task `decision` entries shown read-only; they are never converted or approved."""
    rows: list[dict[str, Any]] = []
    for task in list_tasks(repo):
        try:
            state = load_state(repo, task)
        except WorkflowError:
            rows.append({"task": task, "status": "unavailable"})
            continue
        for entry in state.get("decisions") or []:
            if isinstance(entry, dict):
                rows.append({"task": task, "status": "recorded (delegated), legacy format",
                             "text": entry.get("text"), "evidence": entry.get("evidence"), "by": entry.get("by"),
                             "at": entry.get("at")})
    return rows
