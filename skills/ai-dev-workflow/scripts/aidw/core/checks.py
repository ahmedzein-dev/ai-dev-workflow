"""Running checks, analyzer parsing and built-in checks."""
from __future__ import annotations

import json
import locale
import math
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
from aidw.core.command import command_problem, failure_kind, resolve_executable, split_command  # noqa: F401
from aidw.core import trust as trust_core
from aidw.core.gates import latest_results
from aidw.errors import WorkflowError
from aidw.infra.gitutil import change_set, file_at
from aidw.infra.process import run_process
from aidw.infra.secrets import redact
from aidw.infra.text import read_text, short, write_text
from aidw.store.config import task_dir


ANALYZER_RE = re.compile(
    r"^\s*(error|warning|info)\s+[•?\-]\s+(.+?)\s+[•?\-]\s+(.+?):(\d+):(\d+)\s+[•?\-]\s+([\w.\-]+)\s*$", re.I)
DART_ANALYZER_RE = re.compile(
    r"^\s*(error|warning|info)\s+-\s+(.+?):(\d+):(\d+)\s+-\s+(.+)\s+-\s+([\w.\-]+)\s*$", re.I)
NO_ISSUES_RE = re.compile(r"^\s*No issues found!?(?:\s*\(ran in [\d.]+m?s\))?\s*$", re.I)
ISSUE_COUNT_RE = re.compile(r"^\s*(\d+) issues? found\.?(?:\s*\(ran in [\d.]+m?s\))?\s*$", re.I)
OPTION_RE = re.compile(r"(?<![\w-])--(no-)?fatal-(infos|warnings)(?![\w-])")
SEVERITY_ORDER = ("error", "warning", "info")
MAX_DIAGNOSTIC_LINE = 2000


def _parse_lines(output: str) -> List[Tuple[str, Dict[str, Any]]]:
    """(format, issue) for each diagnostic line; format is 'flutter' (message first) or 'dart' (path first)."""
    found: List[Tuple[str, Dict[str, Any]]] = []
    for line in output.splitlines():
        if len(line) > MAX_DIAGNOSTIC_LINE:  # a diagnostic is never this long; bounds the regex cost of hostile output
            continue
        match = ANALYZER_RE.match(line)
        if match:
            severity, message, path, line_no, _, code = match.groups()
            found.append(("flutter", {"severity": severity.lower(), "message": message.strip(),
                                      "path": path.replace("\\", "/"), "line": int(line_no), "code": code}))
            continue
        match = DART_ANALYZER_RE.match(line)
        if match:
            severity, path, line_no, _, message, code = match.groups()
            found.append(("dart", {"severity": severity.lower(), "message": message.strip(),
                                   "path": path.replace("\\", "/"), "line": int(line_no), "code": code}))
    return found


def parse_analyzer(output: str) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    issues = [issue for _, issue in _parse_lines(output)]
    counts = {s: sum(1 for i in issues if i["severity"] == s) for s in ("error", "warning", "info")}
    return issues, counts


def _expected_exit(tool: str, severity: Optional[str], has_info: bool, fatal_warnings: bool, fatal_infos: bool) -> int:
    """The exit code `dart analyze` or `flutter analyze` returns, measured on Dart 3.14.0 and Flutter 3.50.0."""
    if severity is None:
        return 0
    if severity == "error":
        return 3 if tool == "dart" else 1
    if severity == "warning" and fatal_warnings:
        return 2 if tool == "dart" else 1
    return 1 if fatal_infos and has_info else 0


def analyzer_verdict(output: str, exit_code: Optional[int], fail_on: Sequence[str], command: str) -> Dict[str, Any]:
    """Decide whether analyzer output is recognized, complete and consistent with the exit code. `fail_on` is applied
    by the caller to an accepted verdict. Returns `accepted`, `reason`, `issues`, `counts`, `tool` and `expected`."""
    parsed = _parse_lines(output)
    issues = [issue for _, issue in parsed]
    counts = {s: sum(1 for i in issues if i["severity"] == s) for s in SEVERITY_ORDER}
    formats = {fmt for fmt, _ in parsed}
    summaries = [line for line in output.splitlines()]
    clean = sum(1 for line in summaries if NO_ISSUES_RE.match(line))
    totals = [int(m.group(1)) for m in (ISSUE_COUNT_RE.match(line) for line in summaries) if m]
    flutter_run = bool(re.search(r"\(ran in ", output)) or "flutter" in formats
    tool = "flutter" if flutter_run else ("dart" if "dart" in formats else "none")
    result: Dict[str, Any] = {"accepted": False, "reason": None, "issues": issues, "counts": counts,
                              "tool": tool, "expected": None}

    def reject(reason: str) -> Dict[str, Any]:
        result["reason"] = reason
        return result

    if any(len(line) > MAX_DIAGNOSTIC_LINE for line in summaries):
        return reject(f"output has a line longer than {MAX_DIAGNOSTIC_LINE} characters that cannot be parsed")
    if exit_code is None:
        return reject("run cut short: no exit code")
    if exit_code < 0:
        return reject(f"run cut short: signal {-exit_code}")
    if not clean and not totals:
        return reject("no summary line")
    if len(formats) > 1 or (clean and (issues or sum(totals))):
        return reject("contradictory summary")
    if sum(totals) != len(issues):
        return reject(f"{sum(totals)} issues reported but {len(issues)} parsed")
    chosen: Dict[str, bool] = {}
    seen: Dict[Tuple[str, str], Set[bool]] = {}
    for negated, name in OPTION_RE.findall(command):
        seen.setdefault(("fatal", name), set()).add(not negated)
    if any(len(values) > 1 for values in seen.values()):
        return reject("ambiguous analyzer options")
    for (_, name), values in seen.items():
        chosen[name] = next(iter(values))
    fatal_warnings = chosen.get("warnings", True)
    fatal_infos = chosen.get("infos", tool == "flutter")
    severity = next((s for s in SEVERITY_ORDER if counts[s]), None)
    expected = _expected_exit(tool, severity, counts["info"] > 0, fatal_warnings, fatal_infos)
    result["expected"] = expected
    if exit_code != expected:
        label = f"{severity} output" if severity else "output without issues"
        return reject(f"exit code {exit_code} is not expected for {label}; expected {expected}")
    result["accepted"] = True
    return result


def analyzer_key(item: Dict[str, Any]) -> str:
    return f"{item['severity']}|{item['code']}|{item['path']}|{item['message']}"


def glob_to_regex(pattern: str) -> "re.Pattern[str]":
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif pattern.startswith("**", i):
            out += ".*"
            i += 2
        elif pattern[i] == "*":
            out += "[^/]*"
            i += 1
        elif pattern[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(pattern[i])
            i += 1
    return re.compile("^" + out + "$")


def glob_match(path: str, pattern: str) -> bool:
    return bool(glob_to_regex(pattern).match(path))


def decode_command_output(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode(locale.getpreferredencoding(False), errors="replace")


@dataclass(frozen=True)
class ExecutionResult:
    """What one check execution produced. `output_truncated` is the only truthful signal that the output is
    incomplete; callers never infer it from the output text."""
    code: Optional[int]
    output: str
    duration_s: float
    error: Optional[str]
    timed_out: bool = False
    output_truncated: bool = False
    output_bytes: int = 0
    output_sha256: Optional[str] = None
    leftover_terminated: bool = False
    cleanup_failed: bool = False


TRUNCATED_ERROR = "the output exceeded the retained limit; nothing was verified"


def execute_detailed(repo: Path, command: str, extra: Sequence[str], timeout: int, *,
                     expected: Optional[trust_core.EffectiveCommand] = None) -> ExecutionResult:
    if expected is not None:  # the owner confirmed one effective command: nothing else may start
        try:
            actual = trust_core.effective_command(repo, command, extra)
        except trust_core.UntrustedCommand as exc:
            return ExecutionResult(None, "", 0.0, f"the program changed after it was confirmed ({exc})")
        if actual.identity != expected.identity:
            return ExecutionResult(None, "", 0.0, "the program changed after it was confirmed")
        try:
            result = run_process(actual.start_args(), cwd=repo, timeout=timeout)
        except ValueError as exc:
            return ExecutionResult(None, "", 0.0, f"the check could not be started: {exc}")
        return ExecutionResult(result.returncode, result.output, result.duration_s, result.error, result.timed_out,
                               result.output_truncated, result.output_bytes, result.output_sha256,
                               result.leftover_terminated, result.cleanup_failed)
    try:
        tokens = split_command(command) + list(extra)
    except ValueError as exc:
        return ExecutionResult(None, "", 0.0, f"the command could not be parsed: {exc}")
    if not tokens:
        return ExecutionResult(None, "", 0.0, "the command is empty")
    executable = resolve_executable(tokens[0], repo)
    has_path = "/" in tokens[0] or os.sep in tokens[0]
    if not executable:
        if has_path and (os.path.exists(tokens[0]) or os.path.exists(repo / tokens[0])):
            return ExecutionResult(None, "", 0.0, f"'{tokens[0]}' exists but is not executable")
        return ExecutionResult(None, "", 0.0, f"'{tokens[0]}' was not found on PATH")
    tokens[0] = executable
    try:
        result = run_process(tokens, cwd=repo, timeout=timeout)
    except ValueError as exc:  # a check's timeout_s outside 1..604800 or an invalid argument: recorded, never a crash
        return ExecutionResult(None, "", 0.0, f"the check could not be started: {exc}")
    return ExecutionResult(result.returncode, result.output, result.duration_s, result.error, result.timed_out,
                           result.output_truncated, result.output_bytes, result.output_sha256,
                           result.leftover_terminated, result.cleanup_failed)


class ExecuteResultTuple(tuple):
    """The four values `(code, output, duration, error)` plus, as `.result`, the structured ExecutionResult.
    It compares and unpacks as the plain four-value tuple, so the public contract of `execute` is unchanged."""
    result: ExecutionResult

    def __new__(cls, values: Tuple[Any, ...], result: ExecutionResult) -> "ExecuteResultTuple":
        item = super().__new__(cls, values)
        item.result = result
        return item


def execute(repo: Path, command: str, extra: Sequence[str], timeout: int, *,
            expected: Optional[trust_core.EffectiveCommand] = None) -> Tuple[Optional[int], str, float, Optional[str]]:
    """The four-value contract kept from before. Truncated output is returned as an error so no caller that
    only reads the four values can take partial output for complete output; `run_check` reads the structured
    `.result` (never the text) to tell truncation from failure."""
    result = execute_detailed(repo, command, extra, timeout, expected=expected)
    if result.error is None and result.output_truncated:
        return ExecuteResultTuple((None, "", result.duration_s, TRUNCATED_ERROR), result)
    return ExecuteResultTuple((result.code, result.output, result.duration_s, result.error), result)


def last_line(output: str) -> str:
    lines = [ln.strip() for ln in output.splitlines() if ln.strip()]
    return redact(lines[-1])[:300] if lines else ""


def flatten_keys(value: Any, prefix: str = "") -> Set[str]:
    keys: Set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            name = f"{prefix}.{key}" if prefix else str(key)
            nested = flatten_keys(item, name)
            keys.update(nested or {name})
    return keys


def manifest_dependencies(name: str, text: Optional[str]) -> Optional[Set[str]]:
    if text is None:
        return set()
    if name.endswith("package.json"):
        try:
            data = json.loads(text)
        except ValueError:
            return None
        found: Set[str] = set()
        for key in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
            found.update((data.get(key) or {}).keys())
        return found
    if name.endswith("pubspec.yaml"):
        found = set()
        section = None
        for line in text.splitlines():
            top = re.match(r"^([A-Za-z_][\w]*):", line)
            if top:
                section = top.group(1)
                continue
            entry = re.match(r"^  ([A-Za-z_][\w]*):", line)
            if entry and section in ("dependencies", "dev_dependencies", "dependency_overrides"):
                found.add(entry.group(1))
        return found
    if name.endswith(".txt"):
        return {re.split(r"[<>=!~;\[ ]", ln.strip(), 1)[0].lower() for ln in text.splitlines()
                if ln.strip() and not ln.strip().startswith(("#", "-"))}
    return None


def builtin_check(repo: Path, state: Dict[str, Any], cfg: Dict[str, Any], check: Dict[str, Any]) -> Tuple[str, str, Dict[str, Any]]:
    kind = check["builtin"]
    base = state["baseline"].get("implementation") or state["baseline"].get("start") or {}
    head = base.get("head")
    if kind == "json-key-parity":
        files = check.get("files") or []
        now, then = {}, {}
        for rel in files:
            full = repo / rel
            try:
                now[rel] = flatten_keys(json.loads(read_text(full))) if full.exists() else set()
            except ValueError:
                return "failed", f"{rel} is not valid JSON", {}
            old = file_at(repo, head, rel)
            try:
                then[rel] = flatten_keys(json.loads(old)) if old else set()
            except ValueError:
                then[rel] = set()
        union_now = set().union(*now.values()) if now else set()
        union_then = set().union(*then.values()) if then else set()
        missing_now = {rel: union_now - keys for rel, keys in now.items()}
        missing_then = {rel: union_then - keys for rel, keys in then.items()}
        new_missing = {rel: sorted(keys - missing_then.get(rel, set())) for rel, keys in missing_now.items()}
        new_missing = {rel: keys for rel, keys in new_missing.items() if keys}
        old_missing = {rel: keys for rel, keys in missing_now.items() if keys}
        if new_missing:
            listed = "; ".join(f"{rel} lacks {', '.join(keys[:8])}" for rel, keys in new_missing.items())
            return "failed", f"Missing keys: {listed}", {"missing": new_missing}
        if old_missing:
            return "preexisting", "Only key gaps that existed before the task remain.", {}
        return "passed", f"All {len(union_now)} keys present in {len(files)} files.", {}
    if kind == "rule-scan":
        rules = cfg.get("rules") or []
        changes = change_set(repo, base, state.get("excluded", []))["task"] if base else {}
        new_errors: List[str] = []
        preexisting: List[str] = []
        warnings: List[str] = []
        for rel, digest in changes.items():
            if digest == "deleted":
                continue
            applicable = [r for r in rules if any(glob_match(rel, g) for g in r.get("paths", ["**"]))
                          and not any(glob_match(rel, g) for g in r.get("exclude", []))]
            if not applicable:
                continue
            try:
                current = read_text(repo / rel)
            except OSError:
                continue
            before = file_at(repo, head, rel) or ""
            for rule in applicable:
                regex = re.compile(rule["pattern"], re.M)
                n_now, n_before = len(regex.findall(current)), len(regex.findall(before))
                limit = int(rule.get("max_per_file", 0))
                if n_now <= limit:
                    continue
                entry = f"{rel}: {rule['id']} — {rule['message']}"
                if n_now > max(n_before, limit):
                    (new_errors if rule.get("severity", "error") == "error" else warnings).append(entry)
                elif rule.get("severity", "error") == "error":
                    preexisting.append(entry)
        details = {"new": new_errors, "preexisting": preexisting, "warnings": warnings}
        if new_errors:
            return "failed", f"{len(new_errors)} new rule violation(s): " + "; ".join(new_errors[:5]), details
        summary = f"No new violations in {len(changes)} changed file(s)"
        if warnings:
            summary += f"; {len(warnings)} warning(s): " + "; ".join(warnings[:3])
        return ("preexisting" if preexisting else "passed"), summary, details
    if kind == "manifest-diff":
        added: Dict[str, List[str]] = {}
        unsupported = []
        for rel in check.get("files") or []:
            full = repo / rel
            now_text = read_text(full) if full.exists() else None
            now_deps = manifest_dependencies(rel, now_text)
            old_deps = manifest_dependencies(rel, file_at(repo, head, rel))
            if now_deps is None or old_deps is None:
                if now_text != file_at(repo, head, rel):
                    unsupported.append(rel)
                continue
            new = sorted(now_deps - old_deps)
            if new:
                added[rel] = new
        decisions = " ".join(f"{d.get('text', '')} {d.get('evidence', '')}" for d in state.get("decisions", [])).lower()
        unapproved = [n for names in added.values() for n in names if n.lower() not in decisions]
        if unapproved:
            return "failed", ("New dependencies need the user's recorded approval: " + ", ".join(unapproved) +
                              ". Record it with `decision <task> --text … --evidence …`, then re-run."), {"added": added}
        if unsupported:
            return "failed", "Changed manifests could not be compared automatically: " + ", ".join(unsupported), {}
        if added:
            return "passed", "New dependencies with recorded approval: " + ", ".join(n for v in added.values() for n in v), {}
        return "passed", "No new dependencies.", {}
    raise WorkflowError(f"Unknown built-in check '{kind}'.")


def table_problems(state: Dict[str, Any], fresh: Sequence[str], text: str,
                   judged: Optional[Sequence[str]] = None) -> List[str]:
    """Why the visible check table of verification.md is not in step with the recorded results (corrections FR-6): a
    result that is fresh now and missing from the table (the placeholder after a reset by an older engine), a row that
    is not the latest result of its check, and a row whose result is no longer fresh. Pure and read-only: it never
    edits the file, never runs a check and never restores a stale result. `judged` lists the checks whose freshness is
    decided at all (the required ones, and an outdated optional one); a row of any other check, such as a passing
    optional check or an ad-hoc command, is never reported as stale."""
    match = re.search(r"<!-- aidw:checks:start -->(.*?)<!-- aidw:checks:end -->", text, re.S)
    shown: Dict[str, List[str]] = {}
    if match:
        for line in match.group(1).split("\n"):
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]  # a summary may hold an escaped pipe
            if line.startswith("|") and len(cells) >= 6 and cells[0] not in ("Check", "---"):
                shown[cells[0]] = cells
    latest = latest_results(state)
    problems: List[str] = []
    missing = sorted(c for c in fresh if c not in shown)
    if missing:
        problems.append("the check table of verification.md lacks the fresh result of: " + ", ".join(missing) +
                        " (the results are recorded in state.json; entering TESTING again regenerates the table from the "
                        "results that are still fresh, and no check needs to run for that)")
    superseded = sorted(c for c, cells in shown.items() if c in latest and
                        (cells[-2] != latest[c].get("at") or cells[1] != latest[c].get("status")))
    if superseded:
        problems.append("the check table of verification.md shows a result that is not the latest for: " + ", ".join(superseded))
    stale = sorted(c for c in shown if c not in fresh and c not in superseded and (judged is None or c in judged))
    if stale:
        problems.append("the check table of verification.md shows a result that is no longer fresh for: " + ", ".join(stale))
    return problems


ADVICE_FILES = 20            # state files inspected, newest first by modification time
ADVICE_BYTES = 2 * 1024 * 1024   # a state file larger than this is skipped
ADVICE_RESULTS = 5           # comparable results compared
ADVICE_MARGIN = 1.2          # advise when the timeout is below this multiple of the longest comparable duration


def timeout_advice(repo: Path, check_id: str, digest: str, timeout_s: int) -> Optional[Dict[str, Any]]:
    """An advisory when the configured timeout is likely too short, from durations already recorded in task states
    (corrections FR-7). Comparable results only: the same check id, the same command digest and a full execution (a
    supplemental or targeted run, another command, a result without a digest and the copies a shared run records in
    other tasks never count). A result blocked by a timeout counts as at least its timeout. Bounded: at most
    ADVICE_FILES state files of at most ADVICE_BYTES, nothing written, no process or git call. Unreadable history is
    skipped. Returns None when no advice is due; the configuration is never changed."""
    try:
        root = task_dir(repo, "x").parent
        paths = [p for p in root.glob("*/state.json") if p.is_file()]
        paths.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return None
    found: List[Tuple[str, float]] = []
    for path in paths[:ADVICE_FILES]:
        try:
            if path.stat().st_size > ADVICE_BYTES:
                continue
            data = json.loads(read_text(path))
            entries = data.get("checks") or []
        except (WorkflowError, OSError, ValueError, UnicodeError, AttributeError):
            continue
        for entry in entries if isinstance(entries, list) else []:
            if not isinstance(entry, dict) or entry.get("id") != check_id or entry.get("command_digest") != digest:
                continue
            if entry.get("kind", "result") != "result" or entry.get("supplemental"):
                continue
            shared = entry.get("shared_execution")
            if isinstance(shared, dict) and shared.get("origin") != entry.get("task"):
                continue
            duration = entry.get("duration_s")
            if isinstance(duration, bool) or not isinstance(duration, (int, float)):
                continue
            timeout = entry.get("timeout_s")
            if entry.get("status") == "blocked" and type(timeout) is int:
                duration = max(duration, timeout)
            if duration > 0:
                found.append((str(entry.get("at") or ""), float(duration)))
    found.sort(reverse=True)
    recent = [d for _, d in found[:ADVICE_RESULTS]]
    if not recent:
        return None
    longest = max(recent)
    if timeout_s >= ADVICE_MARGIN * longest:
        return None
    suggested = int(math.ceil(1.5 * longest / 60.0) * 60)
    text = (f"Advisory: check '{check_id}' has timeout_s {timeout_s}, but the longest of its {len(recent)} newest comparable "
            f"recorded run(s) of this command took {longest:.1f} s; a timeout of about {suggested} s would leave room. "
            "The configured timeout is unchanged.")
    return {"check": check_id, "timeout_s": timeout_s, "longest_s": round(longest, 1), "samples": len(recent),
            "suggested_s": suggested, "text": text}


def regenerate_check_block(repo: Path, state: Dict[str, Any]) -> None:
    """Write the visible check table from the recorded results (every latest result)."""
    write_check_block(repo, state, None)


def write_check_block(repo: Path, state: Dict[str, Any], only: Optional[Sequence[str]]) -> None:
    """The check table; `only` limits it to the named checks (the results that are still fresh after a regeneration of
    verification.md, F2.5.3 FR-3)."""
    path = task_dir(repo, state["id"]) / "verification.md"
    if not path.exists():
        return
    latest = latest_results(state)
    if only is not None:
        latest = {k: v for k, v in latest.items() if k in only}
    lines = ["| Check | Status | Summary | Code fingerprint | When | Agent |", "|---|---|---|---|---|---|"]
    for check_id, entry in sorted(latest.items()):
        summary = (entry.get("summary") or entry.get("reason") or "").replace("|", "\\|")
        if entry.get("supplemental") and entry.get("definition"):
            summary = "Supplemental result. " + summary
        kind = entry.get("failure_kind")
        if kind and kind != "exit-nonzero":
            summary += f" [{kind}]"
        lines.append(f"| {check_id} | {entry['status']} | {summary} | `{short(entry.get('fingerprint'), 10)}` | "
                     f"{entry['at']} | {entry['agent']} |")
    baselines = [e for e in state.get("checks", []) if e.get("kind") == "baseline"]
    if baselines:
        lines.append("")
        lines.append(f"Analyzer baseline captured {baselines[-1]['at']}: {baselines[-1].get('summary', '')}")
    if not latest and not baselines:
        lines = ["_No checks recorded yet. Run `workflow.py run <task> <check>`._"]
    block = "<!-- aidw:checks:start -->\n" + "\n".join(lines) + "\n<!-- aidw:checks:end -->"
    text = read_text(path)
    pattern = re.compile(r"<!-- aidw:checks:start -->.*?<!-- aidw:checks:end -->", re.S)
    text = pattern.sub(lambda _: block, text) if pattern.search(text) else text.rstrip("\n") + "\n\n" + block + "\n"
    write_text(path, text)
