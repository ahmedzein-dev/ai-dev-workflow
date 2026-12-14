"""Specification and plan checks."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from aidw.constants import DEFAULT_VAGUE_WORDS, PLAN_NONE_OK, PLAN_SECTIONS
from aidw.errors import WorkflowError
from aidw.infra.text import read_text, sha256_file, sha256_text
from aidw.records.markdown import CHECKBOX_RE, Doc, ID_RE, LABEL_RE, LETTER_RE, TemplateInfo, block_entries, check_ids, check_markers, check_placeholders, check_structure, clean_tokens, is_none_entry, issue, strip_md, target_entries, target_texts
from aidw.core import staleness
from aidw.core.topics import ui_advisories
from aidw.records.parsers import blocking_deps
from aidw.store.config import load_rules, record_template, task_dir, template_path


def spec_rules_and_template(repo: Path, cfg: Dict[str, Any]) -> Tuple[TemplateInfo, Dict[str, Any], str, Optional[str]]:
    path = template_path(repo, cfg)
    rules, rules_rel = load_rules(repo, cfg)
    return TemplateInfo(read_text(path)), rules, cfg["spec_template"], rules_rel


_LEADING_MARKER_RE = re.compile(r"^\s*(?:[-*+]\s+)?(?:(\d+)[.)]|\((\d+)\))\s+\S")
_INLINE_MARKER_RE = re.compile(r"(?<![\w.])\(?(\d+)\)(?=\s)")


def enumerated_conditions(doc: Doc, line: int) -> int:
    """Length of the numbered run 1, 2, 3, … in a requirement: its own line and the indented continuation lines after
    it. Markers are `N.` or `N)` or `(N)` at the start of a line, and `N)` or `(N)` inside a line."""
    texts = [doc.lines[line]]
    for i in range(line + 1, len(doc.lines)):
        text = doc.lines[i]
        if text.strip() and not text[0].isspace():
            break
        texts.append(text)
    numbers: List[int] = []
    for index, text in enumerate(texts):
        body = text.split(":**", 1)[1] if index == 0 and ":**" in text else text
        leading = _LEADING_MARKER_RE.match(body)
        if leading:
            numbers.append(int(leading.group(1) or leading.group(2)))
            body = body[leading.end() - 1:]
        numbers += [int(n) for n in _INLINE_MARKER_RE.findall(body)]
    expected = 1
    for number in numbers:
        if number == expected:
            expected += 1
    return expected - 1


def judgment_flags(doc: Doc, rules: Dict[str, Any], state: Dict[str, Any]) -> List[Dict[str, Any]]:
    flags: List[Dict[str, Any]] = []
    vague = rules.get("vague_words") or list(DEFAULT_VAGUE_WORDS)
    mapping = (state.get("spec_review") or {}).get("map") or {}
    for rule in rules.get("judgment", []):
        for detector in rule.get("detectors", []):
            kind = detector.get("type")
            if kind == "vague-words":
                words = detector.get("words") or vague
                for name, line, text in target_texts(doc, detector["target"]):
                    low = strip_md(text).lower()
                    for word in words:
                        if re.search(r"(?<![a-z0-9])" + re.escape(word.lower()) + r"(?![a-z0-9])", low):
                            flags.append({
                                "id": f"{rule['id']}:{name}:{word}", "rule": rule["id"], "dismissable": True,
                                "line": line + 1,
                                "message": f"{name} uses vague wording \"{word}\" ({rule['rule']}).",
                            })
            elif kind == "inspected-files":
                if not (state.get("discovery") or {}).get("inspected"):
                    flags.append({
                        "id": f"{rule['id']}:no-inspection", "rule": rule["id"], "dismissable": False, "line": None,
                        "message": "No inspected files are recorded. Inspect the project and record it with "
                                   "`discover <task> --inspected <paths>` before proposing structures.",
                    })
            elif kind == "coverage-map":
                prefix = detector.get("of", "FR")
                for ident, _, line, _ in doc.items.get(prefix, []):
                    if not mapping.get(ident):
                        flags.append({
                            "id": f"{rule['id']}:{ident}:unmapped", "rule": rule["id"], "dismissable": False,
                            "line": line + 1,
                            "message": f"{ident} is not mapped to an acceptance criterion, edge case, checklist item "
                                       f"or named test. Record it with `review <task> --map {ident}=AC-1`.",
                        })
            elif kind == "enumerated-conditions":
                prefix, minimum = detector.get("of", "FR"), int(detector.get("min", 3))
                for ident, _, line, _ in doc.items.get(prefix, []):
                    count = enumerated_conditions(doc, line)
                    if count >= minimum:
                        flags.append({
                            "id": f"{rule['id']}:{ident}:enumerated", "rule": rule["id"], "dismissable": True,
                            "line": line + 1,
                            "message": f"{ident} enumerates {count} conditions. Give each condition its own ID, or map each "
                                       f"one with `review <task> --map {ident}=AC-1,AC-2`, so that every mandatory "
                                       "release condition is individually identifiable and has acceptance coverage.",
                        })
            else:
                raise WorkflowError(f"Unknown judgment detector '{kind}' in the template rules file.")
    return flags


def advisory_warnings(doc: Doc, rules: Dict[str, Any], tokens: Set[str],
                      state: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[str]]:
    warnings: List[Dict[str, Any]] = []
    prompts: List[str] = []
    answered = (state.get("spec_review") or {}).get("questions") or {}
    for adv in rules.get("advisory", []):
        kind = adv.get("type")
        if kind == "questions":
            for key, text in adv.get("questions", {}).items():
                if key not in answered:
                    warnings.append(issue(adv["id"], f"Not yet considered: {text}. Record `review <task> --question "
                                                      f"{key}=EC-n` or `--question {key}=n/a:<reason>`."))
        elif kind == "label-mentions":
            entries = target_entries(doc, adv["target"], tokens) or []
            joined = " ".join(entries).lower()
            if entries and not any(word.lower() in joined for word in adv.get("words", [])):
                warnings.append(issue(adv["id"], adv["message"]))
        elif kind == "none-entry":
            entries = target_entries(doc, adv["target"], tokens) or []
            if is_none_entry(entries) is not None:
                warnings.append(issue(adv["id"], adv["message"]))
        elif kind == "prompts":
            prompts.extend(adv.get("prompts", []))
        else:
            raise WorkflowError(f"Unknown advisory type '{kind}' in the template rules file.")
    return warnings, prompts


def checklist_items(doc: Doc, label: Optional[str]) -> List[str]:
    if not label:
        return []
    found = doc.label_range(label)
    if not found:
        return []
    _, start, end, _ = found
    return [m.group(1).strip() for m in (CHECKBOX_RE.match(doc.lines[j]) for j in range(start, end)) if m]


def verification_items(doc: Doc, rules: Dict[str, Any], tpl: TemplateInfo) -> List[Tuple[str, str]]:
    """Items the acceptance matrix must cover: IDs (AC, EC, …) plus checklist entries numbered DW-n."""
    spec = rules.get("verification") or {}
    prefixes = spec.get("ids")
    if prefixes is None:
        prefixes = [p for p in tpl.prefixes if p not in ("FR", "REQ", "R", "NFR")]
    label = spec.get("checklist_label")
    if label is None:
        label = next((lb for lb in tpl.labels if lb.lower().startswith(("done when", "definition of done"))), None)
    items = [(ident, text) for prefix in prefixes for ident, _, _, text in doc.items.get(prefix, [])]
    checklist_prefix = spec.get("checklist_prefix", "DW")
    items += [(f"{checklist_prefix}-{n}", text) for n, text in enumerate(checklist_items(doc, label), 1)]
    return items


def item_id_issues(doc: Doc, prefixes: List[str]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Detect malformed declarations before the Markdown parser omits them."""
    if not prefixes:
        return [], []
    alternatives = "|".join(re.escape(prefix) for prefix in sorted(prefixes, key=len, reverse=True))
    item = re.compile(rf"(?<![\w-])(?:{alternatives})-?\d[\w-]*")
    declared_item = re.compile(rf"(?:{alternatives})(?:[ -]*\d[\w -]*)")
    table_ids = {line: cells[0].strip("* ") for table in doc.tables
                 for line, cells in table["rows"] if cells}
    table_headers = doc.table_meta_lines()
    mandatory, advisory = [], []
    for index, line in enumerate(doc.lines):
        if doc.code[index] or index in table_headers:
            continue
        label = LABEL_RE.match(line)
        declared = table_ids.get(index, label.group(1).strip() if label else "")
        if declared_item.fullmatch(declared.strip("`")) and not ID_RE.fullmatch(declared):
            mandatory.append(issue("M-item-id", "Use a required item ID made of its prefix and a number, "
                                   "for example S3 or AC-1.", index))
        elif any(not ID_RE.fullmatch(match[0]) for match in item.finditer(line)):
            advisory.append(issue("A-item-id", "Check this item reference. Supported IDs have a prefix "
                                  "and a number, for example S3 or AC-1.", index))
    return mandatory, advisory


def spec_check(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Any]:
    return spec_check_content(repo, state, cfg, read_text(task_dir(repo, state["id"]) / "spec.md"))


def spec_check_content(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any], content: str) -> Dict[str, Any]:
    tpl, rules, tpl_rel, rules_rel = spec_rules_and_template(repo, cfg)
    doc = Doc(content)
    tokens = tpl.tokens
    prefixes = rules.get("id_prefixes") or tpl.prefixes
    item_errors, item_warnings = item_id_issues(doc, prefixes)
    mandatory = item_errors + check_structure(doc, tpl) + check_placeholders(doc, tpl) + check_markers(doc) + check_ids(doc, prefixes)
    for rule in rules.get("patterns", []):
        regex = re.compile(rule["regex"], re.I | re.S)
        for name, line, text in target_texts(doc, rule["target"]):
            cleaned = strip_md(clean_tokens(text, tokens))
            if cleaned and not regex.search(cleaned):
                mandatory.append(issue(rule["id"], f"{name}: {rule['message']}", line))
    for rule in rules.get("tables", []):
        for table in doc.tables:
            for index, cells in table["rows"]:
                first = cells[0].strip().strip("*") if cells else ""
                ident = ID_RE.match(first)
                if ident and ident.group(1) == rule["id_prefix"]:
                    rest = [clean_tokens(c, tokens).strip() for c in cells[1:]]
                    if len(rest) < len(table["header"]) - 1 or any(not c or c in ("-", "—") for c in rest):
                        mandatory.append(issue(rule["id"], f"{first}: {rule['message']}", index))
    for rule in rules.get("content_required", []):
        entries = target_entries(doc, rule["target"], tokens)
        kind, _, name = rule["target"].partition(":")
        if kind == "ids":
            name = f"{name}-n items"
        if entries is None:
            continue
        reason = is_none_entry(entries)
        if not entries:
            hint = " Write the entries, or 'None — <reason>'." if rule.get("allow_none") else ""
            mandatory.append(issue("M-content", f"'{name}' has no content.{hint}"))
        elif reason is not None and not rule.get("allow_none"):
            mandatory.append(issue("M-content", f"'{name}' must describe real content; it cannot be None."))
        elif reason == "":
            mandatory.append(issue("M-content", f"'{name}' says None without a reason; write 'None — <reason>'."))
    for dep in blocking_deps(repo, state, ("spec",)):
        mandatory.append(issue("M-dependency", f"{dep['id']} ({dep['summary']}) still blocks the spec — owner: {dep['owner'] or 'unassigned'}."))
    spec_hash = sha256_text(content)
    review = state.get("spec_review") or {}
    current = review if review.get("spec_sha256") == spec_hash else {}
    dismissed = review.get("dismissed") or {}
    flags = [f for f in judgment_flags(doc, rules, state) if not (f["dismissable"] and f["id"] in dismissed)]
    judgment = {}
    for rule in rules.get("judgment", []):
        recorded = (current.get("rules") or {}).get(rule["id"], {})
        judgment[rule["id"]] = {"rule": rule["rule"], "source": rule.get("source", ""),
                                "status": recorded.get("status", "pending"), "note": recorded.get("note", "")}
    eligible = {ident for ident, _ in verification_items(doc, rules, tpl)}
    mandatory += [issue("M-count", p) for p in condition_count_problems(doc, eligible, review.get("map") or {})]
    warnings, prompts = advisory_warnings(doc, rules, tokens, state)
    warnings += item_warnings
    warnings += [issue("T-design", message) for message in ui_advisories(repo, state)]
    template_changed = bool(state.get("template", {}).get("sha256")) and \
        state["template"]["sha256"] != sha256_file(template_path(repo, cfg))
    return {
        "task": state["id"], "spec_sha256": spec_hash, "template": tpl_rel, "rules": rules_rel,
        "mandatory": mandatory, "flags": flags, "judgment": judgment, "advisory": warnings, "prompts": prompts,
        "ids": {p: [ident for ident, _, _, _ in doc.items.get(p, [])] for p in prefixes},
        "verification_items": [i for i, _ in verification_items(doc, rules, tpl)],
        "template_changed": template_changed,
        "ready": not mandatory and not flags and all(j["status"] == "pass" for j in judgment.values()),
    }


_DECLARED_COUNT = re.compile(r"(?<![\w-])count:\s*([0-9]{1,9})\b", re.IGNORECASE)


def condition_count_problems(doc: Doc, eligible: Set[str], mapping: Dict[str, Any],
                             rows: Optional[Dict[str, Dict[str, str]]] = None) -> List[str]:
    problems = []
    for ident, _, _, value in doc.items.get("FR", []):
        for match in _DECLARED_COUNT.finditer(value):
            count = int(match[1])
            targets = set(mapping.get(ident) or ()) & (eligible - {ident})
            if len(targets) < count:
                problems.append(f"{ident}: map the declared {count} conditions to distinct verification item IDs.")
            elif rows is not None:
                recorded = {key for key in targets if rows.get(key, {}).get("status") and
                            LETTER_RE.search(rows[key].get("evidence", ""))}
                if len(recorded) < count:
                    problems.append(f"{ident}: record a matrix result for each of the {count} declared conditions.")
    return problems


def plan_check(repo: Path, state: Dict[str, Any]) -> Dict[str, Any]:
    return plan_check_content(repo, state, read_text(task_dir(repo, state["id"]) / "plan.md"))


def plan_check_content(repo: Path, state: Dict[str, Any], text: str) -> Dict[str, Any]:
    tpl = TemplateInfo(read_text(record_template("plan.md")))
    doc = Doc(text)
    mandatory = check_structure(doc, tpl, "M-plan") + check_placeholders(doc, tpl, "M-plan") + check_markers(doc)
    if not doc.items.get("S"):
        mandatory.append(issue("M-plan", "Implementation Steps lists no steps (- **S1:** …)."))
    item_errors, item_warnings = item_id_issues(doc, ["S"])
    mandatory += check_ids(doc, ["S"], "M-plan") + item_errors
    for name in PLAN_SECTIONS:
        section = doc.section_range(name, contains=True)
        if section is None:
            continue
        _, start, end = section
        entries = block_entries(doc, start, end, "", tpl.tokens)
        reason = is_none_entry(entries)
        if not entries:
            mandatory.append(issue("M-plan", f"Section '{name}' is empty."))
        elif reason is not None and name not in PLAN_NONE_OK:
            mandatory.append(issue("M-plan", f"Section '{name}' cannot be None."))
        elif reason == "":
            mandatory.append(issue("M-plan", f"Section '{name}' says None without a reason."))
    for dep in blocking_deps(repo, state, ("spec", "plan")):
        mandatory.append(issue("M-dependency", f"{dep['id']} ({dep['summary']}) still blocks the plan."))
    # F5.3.1: every canonical ADR ID is a citation; a cited ADR that is not yet valid is advisory here (the owner can
    # approve the decisions with the plan) and refuses the plan approval itself.
    cited, citation_problems = staleness.plan_decisions(repo, text)
    mandatory += [issue("M-decision", message) for message in citation_problems]
    warnings = item_warnings
    for name in ("Current Behavior", "Proposed Solution", "Affected Areas"):
        section = doc.section_range(name, contains=True)
        if section and not re.search(r"`[^`]*[/.][^`]*`", "\n".join(doc.lines[section[1]:section[2]])):
            warnings.append(issue("A-plan", f"'{name}' cites no files; name the existing code the plan is based on."))
    warnings += [issue("A-decision", f"{entry['id']} is {entry['reason']}; plan approval needs it approved and "
                                     "current.") for entry in cited if entry["status"] != "valid"]
    return {"task": state["id"], "plan_sha256": sha256_text(text), "mandatory": mandatory, "advisory": warnings,
            "steps": [ident for ident, _, _, _ in doc.items.get("S", [])], "decisions": cited,
            "ready": not mandatory}
