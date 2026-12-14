"""Read-only task provenance and consistency checks for baseline pull request CI."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any, Optional

ENGINE = Path("skills/ai-dev-workflow/scripts/workflow.py")
TASKS = ".ai-dev-workflow/tasks/"
TASK = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SHA = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})")
SNAPSHOT = re.compile(r"approved/(spec|plan)\.v([1-9][0-9]*)\.md")
TASK_DOCUMENTS = {"spec.md", "plan.md", "dependencies.md", "verification.md", "audit.md", "report.md"}
RECORD_LIMIT = 4 * 1024 * 1024
TREE_LIMIT = 8 * 1024 * 1024
COLLECTIONS = {"history": None, "decisions": None, "checkpoints": 60, "checks": 200}
# These are regenerated views or caches. The candidate's engine validates current evidence.
DERIVED = {"updated_at", "last_checkpoint", "matrix_context", "audit_context", "report_context"}


class Refusal(ValueError):
    """A privacy-safe diagnostic with no source record values."""


def git(*args: str, limit: int = TREE_LIMIT) -> bytes:
    with subprocess.Popen(["git", "--no-replace-objects", *args], stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as process:
        assert process.stdout is not None
        try:
            data = process.stdout.read(limit + 1)
            if len(data) > limit:
                raise Refusal("Git object inspection exceeded its size limit.")
            if process.wait(timeout=20):
                raise Refusal("Git object inspection failed. Fetch the full event history and retry.")
        finally:
            if process.poll() is None:
                process.kill()
    return data


def event_revisions(base: str, head: str, candidate: str) -> list[str]:
    if any(not SHA.fullmatch(rev) for rev in (base, head, candidate)):
        raise Refusal("Expected complete commit IDs from the pull request event.")
    actual = git("rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
    parents = git("rev-list", "--parents", "-n", "1", candidate).decode("ascii").split()
    if actual != candidate or parents != [candidate, base, head]:
        raise Refusal("Checkout and pull request revisions disagree. Retry with the current merge candidate.")
    if git("--no-optional-locks", "status", "--porcelain", "-z", "--untracked-files=all"):
        raise Refusal("The merge candidate checkout is dirty. Use a clean checkout and retry.")
    bases = git("merge-base", "--all", base, head).decode("ascii").splitlines()
    if len(bases) != 1 or not SHA.fullmatch(bases[0]):
        raise Refusal("The branches lack a unique merge base. Reconcile their histories before retrying.")
    return [bases[0], base, head, candidate]


def records(revision: str) -> dict[str, dict[str, str]]:
    files: dict[str, dict[str, str]] = {}
    for entry in git("ls-tree", "--full-tree", "-r", "-z", revision, "--", ".ai-dev-workflow").split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        path = name.decode("utf-8", errors="surrogateescape")
        if mode in {"120000", "160000"}:
            raise Refusal("Unsafe link or submodule in tracked workflow records.")
        if not path.startswith(TASKS):
            continue
        task, _, local = path[len(TASKS):].partition("/")
        if local not in TASK_DOCUMENTS | {"state.json"} and not SNAPSHOT.fullmatch(local) and not local.startswith("evidence-history/"):
            continue
        if len(task) > 60 or not TASK.fullmatch(task) or kind != "blob" or mode != "100644":
            raise Refusal("Invalid tracked task path or object mode in workflow records.")
        files.setdefault(task, {})[local] = oid
    return files


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()[:16]


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise Refusal("Workflow JSON contains duplicate keys.")
        result[key] = value
    return result


def json_blob(oid: str) -> Any:
    try:
        return json.loads(git("cat-file", "blob", oid, limit=RECORD_LIMIT), object_pairs_hook=unique_object)
    except (ValueError, RecursionError) as exc:
        raise Refusal("Invalid or unreadable JSON in workflow records.") from exc


def snapshot_digest(oid: str) -> str:
    raw = git("cat-file", "blob", oid, limit=RECORD_LIMIT)
    return hashlib.sha256(raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n").encode()).hexdigest()


def state_for(task: str, files: dict[str, str]) -> dict[str, Any]:
    if not files:
        return {}
    if "state.json" not in files:
        raise Refusal(f"{task}: approved or archived records have no tracked task state.")
    state = json_blob(files["state.json"])
    if (not isinstance(state, dict) or state.get("id") != task or
            type(state.get("schema")) is not int or state["schema"] != 1 or
            not isinstance(state.get("approvals"), dict) or
            state.get("status") not in ("active", "paused", "closed")):
        raise Refusal(f"{task}: tracked task state is invalid.")
    for section in COLLECTIONS:
        entries = state.get(section, [])
        if not isinstance(entries, list) or any(not isinstance(entry, dict) for entry in entries):
            raise Refusal(f"{task}: invalid {section} collection.")
    for document, approval in state["approvals"].items():
        if not approval:
            continue
        if (document not in ("spec", "plan") or not isinstance(approval, dict) or
                type(approval.get("version")) is not int or approval["version"] < 1):
            raise Refusal(f"{task}: invalid approval metadata.")
        path = f"approved/{document}.v{approval['version']}.md"
        if (approval.get("snapshot") != path or path not in files or
                snapshot_digest(files[path]) != approval.get("sha256")):
            raise Refusal(f"{task}: approval has a missing or mismatched snapshot.")
    for entry in state.get("history", []):
        if entry.get("event") != "approved":
            continue
        document, version, short = entry.get("document"), entry.get("version"), entry.get("sha256")
        path = f"approved/{document}.v{version}.md"
        if (not SNAPSHOT.fullmatch(path) or path not in files or not isinstance(short, str) or
                not re.fullmatch(r"[a-f0-9]{8,64}", short) or not snapshot_digest(files[path]).startswith(short)):
            raise Refusal(f"{task}: historical approval has a missing or mismatched snapshot.")
    return state


def retained_entries(original: list[bytes], candidate: list[bytes], limit: Optional[int]) -> list[bytes]:
    if not limit or len(candidate) != limit:
        return original
    # The engine evicts the oldest rows only after an append. An overlapping suffix
    # establishes which previously observed rows are still inside the retention window.
    positions = [index for index, entry in enumerate(original) if candidate and entry == candidate[0]]
    for start in positions:
        suffix = original[start:]
        if candidate[:len(suffix)] == suffix and len(candidate) > len(suffix):
            return suffix
    return original


def is_subsequence(original: list[bytes], candidate: list[bytes]) -> bool:
    available = iter(candidate)
    return all(any(expected == entry for entry in available) for expected in original)


def check_collection(task: str, section: str, states: list[dict[str, Any]]) -> None:
    common, left, right, result = [[canonical(entry) for entry in state.get(section, [])] for state in states]
    limit = COLLECTIONS[section]
    if Counter(result) - (Counter(left) | Counter(right)):
        raise Refusal(f"{task}: {section} contains entries with no source provenance.")
    if any(not is_subsequence(retained_entries(entries, result, limit), result)
           for entries in (common, left, right)):
        raise Refusal(f"{task}: {section} loses or reorders provenance "
                      f"(base {digest(states[1].get(section))}, head {digest(states[2].get(section))}, "
                      f"candidate {digest(states[3].get(section))}).")


def compare_value(task: str, section: str, values: list[Any]) -> None:
    common, left, right, result = values
    if left == right:
        required = left
    elif left == common:
        required = right
    elif right == common:
        required = left
    else:
        raise Refusal(f"{task}: {section} conflicts (base {digest(left)}, head {digest(right)}).")
    if result != required:
        raise Refusal(f"{task}: {section} changed or was lost in the candidate "
                      f"(expected {digest(required)}, candidate {digest(result)}).")
    if left != right:
        changed = "base" if right == common else "head"
        print(f"{task}: {section} retained from {changed} ({digest(required)}).")


def evidence_pairs(task: str, state: dict[str, Any], files: dict[str, str]) -> dict[int, Any]:
    revision = state.get("evidence_revision")
    if revision is None:
        return {}
    if not isinstance(revision, dict) or type(revision.get("number")) is not int or revision["number"] < 1:
        raise Refusal(f"{task}: invalid evidence generation.")
    number = revision["number"]
    approvals = [state["approvals"].get(name, {}).get("sha256") for name in ("spec", "plan")]
    current = revision.get("pair")
    if state.get("stage") in ("PLANNING", "PLAN_APPROVAL") and current == [approvals[0], None]:
        approvals[1] = None
    if current != approvals or not approvals[0] or state.get("evidence_pending"):
        raise Refusal(f"{task}: the current evidence generation and approved documents disagree.")
    pairs = {number: current}
    pointers = revision.get("archive")
    if pointers is not None:
        if not isinstance(pointers, dict) or pointers.get("number") != number - 1:
            raise Refusal(f"{task}: invalid evidence archive reference.")
        name = f"evidence-history/revision-{number - 1}.json"
        if name not in files:
            raise Refusal(f"{task}: the referenced evidence archive is missing.")
        archive = git("cat-file", "blob", files[name], limit=RECORD_LIMIT).decode("utf-8")
        if hashlib.sha256(canonical(archive.replace("\r\n", "\n").replace("\r", "\n"))).hexdigest() != pointers.get("digest"):
            raise Refusal(f"{task}: the referenced evidence archive digest differs.")
    known = {document: {snapshot_digest(oid) for path, oid in files.items()
                        if (match := SNAPSHOT.fullmatch(path)) and match[1] == document}
             for document in ("spec", "plan")}
    for name, oid in files.items():
        match = re.fullmatch(r"evidence-history/revision-([0-9]+)\.json", name)
        if match:
            historical = int(match[1])
            archived = json_blob(oid)
            pair = archived.get("pair") if isinstance(archived, dict) else None
            if (historical >= number or not isinstance(pair, list) or len(pair) != 2 or
                    any(value is not None and (not isinstance(value, str) or value not in known[document])
                        for document, value in zip(("spec", "plan"), pair))):
                raise Refusal(f"{task}: evidence archive generation or approval pair is invalid.")
            pairs[historical] = pair
    return pairs


def compare_document(task: str, path: str, objects: list[Optional[str]]) -> None:
    common, left, right, candidate = objects
    if left == common or right == common or left == right or not all(objects):
        compare_value(task, path, objects)
        return
    with tempfile.TemporaryDirectory() as directory:
        inputs = [Path(directory) / name for name in ("base", "ancestor", "head")]
        for destination, oid in zip(inputs, (left, common, right)):
            assert oid is not None
            destination.write_bytes(git("cat-file", "blob", oid, limit=RECORD_LIMIT))
        # Compare with a clean three-way merge without changing either branch or the candidate.
        result = subprocess.run(["git", "merge-file", "--stdout", *map(str, inputs)],
                                capture_output=True, timeout=20)
        assert candidate is not None
        if result.returncode or result.stdout != git("cat-file", "blob", candidate, limit=RECORD_LIMIT):
            raise Refusal(f"{task}: {path} has unresolved document changes "
                          f"(base {digest(left)}, head {digest(right)}).")


def compare_task(task: str, versions: list[dict[str, str]]) -> None:
    states = [state_for(task, files) for files in versions]
    if any(states[:3]) and not states[3]:
        raise Refusal(f"{task}: candidate drops the entire task record.")
    for path in sorted(set().union(*(files.keys() for files in versions))):
        objects = [files.get(path) for files in versions]
        if path in TASK_DOCUMENTS:
            compare_document(task, path, objects)
        elif path != "state.json":
            label = "approved snapshot" if SNAPSHOT.fullmatch(path) else "evidence archive"
            values = [snapshot_digest(oid) if oid is not None else None for oid in objects] if SNAPSHOT.fullmatch(path) else objects
            origins = set(values[:3]) - {None}
            if len(origins) > 1:
                raise Refusal(f"{task}: {label} conflicts (base {digest(values[1])}, head {digest(values[2])}).")
            if not origins or values[3] not in origins:
                raise Refusal(f"{task}: {label} was altered or lost (expected {digest(next(iter(origins), None))}, "
                              f"candidate {digest(values[3])}).")
    sections = set().union(*(state.keys() for state in states))
    for section in sorted(sections - DERIVED - COLLECTIONS.keys()):
        values = [state.get(section) for state in states]
        if section in {"approvals", "progress"} and all(value is None or isinstance(value, dict) for value in values):
            mappings: list[dict[str, Any]] = [value if isinstance(value, dict) else {} for value in values]
            for key in set().union(*(value.keys() for value in mappings)):
                compare_value(task, section, [value.get(key) for value in mappings])
        else:
            label = section if section in {"status", "stage", "evidence_revision", "baseline"} else "task field"
            compare_value(task, label, values)
    for section in COLLECTIONS.keys() & sections:
        check_collection(task, section, states)
    pairs = [evidence_pairs(task, state, files) for state, files in zip(states, versions)]
    for state, source_pairs in zip(states[:3], pairs[:3]):
        for entry in state.get("checks", []):
            generation = entry.get("generation")
            if generation is None:
                continue
            if (type(generation) is not int or generation not in source_pairs or
                    source_pairs[generation] != pairs[3].get(generation)):
                raise Refusal(f"{task}: retained check evidence cannot be tied to its original approval pair.")



def engine_json(*args: str) -> dict[str, Any]:
    result = subprocess.run([sys.executable, "-B", str(ENGINE), *args, "--json"],
                            capture_output=True, timeout=60,
                            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})
    if result.returncode:
        raise Refusal(f"Workflow {args[0]} refused the candidate. Run that command locally to inspect the details.")
    try:
        value = json.loads(result.stdout)
    except ValueError as exc:
        raise Refusal(f"Workflow {args[0]} returned unreadable results.") from exc
    if not isinstance(value, dict):
        raise Refusal(f"Workflow {args[0]} did not return a record object.")
    return value


def allowed_outcomes(task: str, repo: Optional[Path] = None) -> list[str]:
    args = ["outcome", task]
    if repo is not None:
        args.extend(("--repo", str(repo)))
    allowed = engine_json(*args).get("allowed")
    if not isinstance(allowed, list) or not allowed or not all(isinstance(status, str) for status in allowed):
        raise Refusal(f"{task}: workflow outcome did not provide a valid status limit.")
    return allowed


def source_allows_closure(task: str, outcome: str, revision: str) -> bool:
    # Use the candidate engine against the originating code and records. This is
    # an assessment of existing evidence, not a rerun or a pass on merged code.
    with tempfile.TemporaryDirectory() as directory:
        checkout = Path(directory) / "source"
        subprocess.run(["git", "clone", "--quiet", "--shared", "--no-checkout", ".", str(checkout)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        subprocess.run(["git", "-C", str(checkout), "checkout", "--quiet", "--detach", revision],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        return outcome in allowed_outcomes(task, checkout)


def verify_candidate(tasks: list[str], revisions: list[str], versions: list[dict[str, dict[str, str]]]) -> None:
    if engine_json("check").get("ok") is not True:
        raise Refusal("Workflow check reported inconsistent records. Inspect the candidate with workflow check.")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ENGINE.parent.resolve()))
    parse_report = importlib.import_module("aidw.records.parsers").parse_report
    for task in tasks:
        candidate = versions[3][task]
        state = state_for(task, candidate)
        allowed = allowed_outcomes(task)
        if state["status"] != "closed":
            continue
        claimed = state.get("outcome")
        if not isinstance(claimed, str) or parse_report(Path.cwd(), task).get("status") != claimed:
            raise Refusal(f"{task}: report status disagrees with the recorded closure.")
        if claimed in allowed:
            continue
        # Each source must supply the complete closure, not a mix of evidence
        # and judgment assembled from different branches.
        sources = {revision for revision, tree in zip(revisions[1:3], versions[1:3])
                   if tree.get(task) == candidate}
        if not any(source_allows_closure(task, claimed, revision) for revision in sorted(sources)):
            raise Refusal(f"{task}: recorded closure exceeds the outcome supported by its evidence.")
        print(f"{task}: historical closure verified against its source commit.")
    print(f"Workflow check passed. Outcome evaluated for {len(tasks)} changed tasks.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--provenance-only", action="store_true", help="Compare records without invoking the engine.")
    args = parser.parse_args()
    try:
        revisions = event_revisions(args.base, args.head, args.candidate)
        versions = [records(rev) for rev in revisions]
        tasks = sorted(set().union(*(tree.keys() for tree in versions)))
        changed = []
        for task in tasks:
            files = [tree.get(task, {}) for tree in versions]
            if not all(tree == files[0] for tree in files[1:]):
                compare_task(task, files)
                changed.append(task)
        if not args.provenance_only:
            verify_candidate(changed, revisions, versions)
        print(f"Recorded provenance agrees for {len(tasks)} tracked tasks.")
    except Refusal as exc:
        print(f"{exc} Inspect the named task and reconcile through workflow commands, then rerun CI.",
              file=sys.stderr)
        return 1
    except (OSError, ValueError, RecursionError, subprocess.SubprocessError):
        print("Record comparison could not be established. Check the tracked records and rerun CI.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
