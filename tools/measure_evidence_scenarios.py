#!/usr/bin/env python3
"""Measure evidence handling on six scenarios against any engine (F2.5.3, FR-19).

    python3 tools/measure_evidence_scenarios.py --engine <path to skills/ai-dev-workflow/scripts> [--scenarios SC-1,SC-3]

Each scenario builds a throwaway git project, drives the engine's own commands in process (the same way the test
suite does, with the owner's trust confirmation replaced by a test double) and prints JSON. Executions are counted
by a marker that every stub check appends to a file outside the project, never estimated. Stage cycles are counted
from the task history, rows re-authored from the rows the script must write again. Elapsed time is wall-clock time
of the real commands; `projected_seconds` multiplies executions by the durations of the F2.5.1 incident and is an
ESTIMATE, labelled as such. A scenario that needs a command the engine does not have (`run --also`, scoped
declarations) reports that and measures the behavior that engine really has.
"""
from __future__ import annotations

import argparse
import contextlib
from functools import lru_cache
import io
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from unittest import mock

PY = sys.executable
INCIDENT_TASK = "evidence-v2-f2-5-1"


@lru_cache(maxsize=4)
def incident_unit_duration(repo: Path) -> Optional[float]:
    """Use the last recorded successful full unit execution of the original incident."""
    path = repo / ".ai-dev-workflow" / "tasks" / INCIDENT_TASK / "state.json"
    if not path.is_file():
        return None
    state = json.loads(path.read_text(encoding="utf-8"))
    for entry in reversed(state.get("checks", [])):
        duration = entry.get("duration_s")
        if (entry.get("id") == "unit" and entry.get("kind", "result") == "result" and entry.get("status") == "passed"
                and not entry.get("supplemental") and type(duration) in (int, float) and duration > 0):
            return float(duration)
    return None


def estimate_duration() -> Optional[float]:
    return incident_unit_duration(Path(__file__).resolve().parents[1])

SPEC = """# Feature Specification: Saved favorites

## Summary

**Problem:** Returning users cannot find items they liked without searching again.
**Outcome:** A signed-in user can save an item to favorites and see the list later.

## Requirements

- **REQ-1:** A heart button on each item toggles whether the item is saved.
- **REQ-2:** The favorites screen lists saved items, newest first.

**Not included:**
- Sharing favorites with other users

## Edge Cases

| ID | Situation | Expected behavior |
|----|-----------|-------------------|
| EC-1 | The network drops while saving | The heart reverts and "No connection" appears with Retry. |

## Constraints

- **Must not change:** The item card layout, apart from the heart slot.
- **Structures:** None — the change stays inside the existing app.py module.
- **New dependencies:** None

## Acceptance Criteria

- **AC-1:** Given a signed-in user, when they tap an empty heart, then the item appears first in favorites.

**Definition of done:**
- [ ] Every requirement and edge case behaves as specified
- [ ] The unit test for favorites passes
"""
PLAN = """# Implementation Plan: Saved favorites

> Spec: v1 approved

## 1. Goal

Let signed-in users save items and list them.

## 2. Current Behavior

Items render from `app.py` with no saved state.

## 3. Proposed Solution

Add a favorites set in `app.py`, following the existing module structure.

## 4. Affected Areas

`app.py` only.

## 5. Implementation Steps

- **S1:** Add the favorites toggle and list (REQ-1, REQ-2, EC-1).

## 6. Important Technical Decisions

None — single-module change.

## 7. Edge Cases

EC-1: revert the toggle when saving fails.

## 8. Testing Plan

The unit check covers AC-1 and EC-1.

## 9. Risks and Dependencies

None — no shared code is touched.

## 10. Expected Result

Users can save and list favorites.
"""
TABLE_HEADER = "|------|--------|----------|\n"


class Project:
    """A throwaway project, an isolated engine home and an in-process command runner."""

    def __init__(self, engine: Path, label: str, spec: List[Tuple[str, bool]], files: Dict[str, str],
                 targeted: bool = False) -> None:
        self.engine = engine
        self.root_dir = Path(tempfile.mkdtemp(prefix=f"aidw-measure-{label}-"))
        self.repo = self.root_dir / "repo"
        self.markers = self.root_dir / "markers"
        self.home = self.root_dir / "home"
        for path in (self.repo, self.markers, self.home):
            path.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "measure@example.com")
        self.git("config", "user.name", "Measure")
        self.git("config", "commit.gpgsign", "false")
        for rel, text in files.items():
            self.write(rel, text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.checks = [{"id": check, "name": check, "command": stub(str(self.markers), check, fail_first, targeted),
                        "required": True, **({"accepts_args": True} if targeted else {})} for check, fail_first in spec]
        self._env = mock.patch.dict(os.environ, {"AI_DEV_WORKFLOW_HOME": str(self.home / ".ai-dev-workflow"),
                                                 "AI_DEV_WORKFLOW_AGENT": "measure-agent"})
        self._env.start()
        self._account = mock.patch("aidw.store.trust.account_home", return_value=self.home)
        self._account.start()
        from aidw import api
        self._gate = mock.patch.object(api, "_trust_gate", self._confirming_gate(api._trust_gate))
        self._gate.start()
        config = self.root_dir / "config.json"
        config.write_text(json.dumps({"checks": self.checks}), encoding="utf-8")
        template = engine.parents[2] / "examples" / "templates" / "example-spec-template.md"
        self.call("init", "--template", str(template), "--commit", "all", "--config", str(config))

    @staticmethod
    def _confirming_gate(real: Any) -> Any:
        from aidw.core import trust as trust_core
        from aidw.store import trust as trust_store

        def gate(root: Any, check_id: Any, command: Any, extra_args: Any) -> Any:
            try:
                effective = trust_core.effective_command(root, command, extra_args)
            except trust_core.UntrustedCommand:
                return real(root, check_id, command, extra_args)

            def add(entries: Dict[str, Any]) -> Dict[str, Any]:
                entries[effective.identity] = {"command": effective.display(), "executable": effective.executable,
                                               "checks": [check_id] if check_id else [], "at": "measure",
                                               "channel": "A0", "agent": "measure-agent", "evidence": "measurement"}
                return entries
            trust_store.update_entries(root, add)
            return real(root, check_id, command, extra_args)
        return gate

    def close(self) -> None:
        self._gate.stop()
        self._account.stop()
        self._env.stop()
        shutil.rmtree(self.root_dir, ignore_errors=True)

    def git(self, *args: str, cwd: Optional[Path] = None) -> str:
        return subprocess.run(["git", *args], cwd=str(cwd or self.repo), check=True, capture_output=True,
                              text=True).stdout

    def write(self, rel: str, text: str) -> None:
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def call(self, command: str, *args: str) -> Tuple[int, str]:
        import workflow
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = workflow.main([command, "--repo", str(self.repo), *args])
            except SystemExit as exc:  # argparse rejects an option the engine does not have
                code = int(exc.code) if isinstance(exc.code, int) else 2
        return code, out.getvalue() + err.getvalue()

    def must(self, command: str, *args: str) -> str:
        code, text = self.call(command, *args)
        if code != 0:
            raise RuntimeError(f"{command} {' '.join(args)} exited {code}: {text}")
        return text

    def runs(self, check: str) -> int:
        marker = self.markers / f"{check}.log"
        return marker.read_text(encoding="utf-8").count("x") if marker.exists() else 0

    def targeted_runs(self, check: str) -> int:
        marker = self.markers / f"{check}.targeted.log"
        return marker.read_text(encoding="utf-8").count("x") if marker.exists() else 0

    def total_runs(self) -> int:
        return sum(self.runs(str(c["id"])) for c in self.checks)

    def state(self, task: str) -> Dict[str, Any]:
        path = self.repo / ".ai-dev-workflow" / "tasks" / task / "state.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def task_file(self, task: str, name: str) -> Path:
        return self.repo / ".ai-dev-workflow" / "tasks" / task / name

    def to_testing(self, task: str, title: str = "Saved favorites") -> None:
        self.must("new", task, "--title", title, "--invocation", "/ai-dev-workflow measure evidence handling")
        self.must("discover", task, "--inspected", "app.py", "--summary", "Add favorites to app.py; no sharing.")
        self.must("stage", task, "DEPENDENCIES")
        self.task_file(task, "dependencies.md").write_text(
            "# Dependencies: Saved favorites\n\nNo dependencies identified — the change is local to app.py.\n",
            encoding="utf-8")
        self.must("stage", task, "SPECIFICATION")
        self.task_file(task, "spec.md").write_text(SPEC, encoding="utf-8")
        self.must("review", task, "--map", "REQ-1=AC-1", "--map", "REQ-2=test:favorites list test",
                  "--pass", "J1", "--pass", "J2", "--pass", "J3", "--pass", "J4",
                  "--note", "J3=No new structures; extends the existing app.py module.")
        self.must("stage", task, "SPEC_APPROVAL")
        self.must("approve", task, "spec", "--evidence", "Approve spec v1")
        self.task_file(task, "plan.md").write_text(PLAN, encoding="utf-8")
        self.must("stage", task, "PLAN_APPROVAL")
        self.must("approve", task, "plan", "--evidence", "Plan approved, go ahead")
        self.must("preflight", task)
        self.write("app.py", f"FAVORITES = set()  # {task}\nprint('hello')\n")
        self.must("step", task, "S1", "done")
        self.must("stage", task, "TESTING")

    def rows_text(self, task: str) -> str:
        return self.task_file(task, "verification.md").read_text(encoding="utf-8")

    def matrix_rows(self, task: str) -> List[str]:
        text = self.rows_text(task)
        if TABLE_HEADER not in text:
            return []
        block = text.split(TABLE_HEADER, 1)[1].split("\n\n", 1)[0]
        return [line for line in block.splitlines() if line.startswith("|")]

    def write_rows(self, task: str, rows: List[str]) -> None:
        text = self.rows_text(task)
        if TABLE_HEADER not in text:
            raise RuntimeError("the acceptance matrix header is missing")
        self.task_file(task, "verification.md").write_text(
            text.replace(TABLE_HEADER, TABLE_HEADER + "\n".join(rows) + "\n", 1), encoding="utf-8")

    def check_table_ids(self, task: str) -> List[str]:
        text = self.rows_text(task)
        if "<!-- aidw:checks:start -->" not in text:
            return []
        block = text.split("<!-- aidw:checks:start -->", 1)[1].split("<!-- aidw:checks:end -->", 1)[0]
        return [line.split("|")[1].strip() for line in block.splitlines()[3:] if line.startswith("| ")]

    def cycles(self, task: str) -> int:
        """Re-entries into TESTING after the first (each one is a stage cycle through FIXING)."""
        entries = [e for e in self.state(task)["history"] if e.get("event") == "stage" and e.get("to") == "TESTING"]
        return max(0, len(entries) - 1)

    def fingerprint(self) -> str:
        from aidw.infra.gitutil import code_fingerprint
        return code_fingerprint(self.repo)

    def stale_required(self, task: str) -> List[str]:
        from aidw import api
        from aidw.core import gates
        root, cfg, state = api._task(self.repo, task)
        return [check["id"] for check, _, fresh in gates.check_freshness(root, state, cfg)
                if check.get("required") and fresh != "fresh"]


def stub(project_markers: str, check: str, fail_first: bool = False, targeted: bool = False) -> str:
    marker = Path(project_markers) / f"{check}.log"
    if targeted:  # a full execution is marked in <check>.log, a targeted one (extra arguments) in <check>.targeted.log
        other = Path(project_markers) / f"{check}.targeted.log"
        code = ("import sys,os;a=r'%s';b=r'%s';open(b if len(sys.argv)>1 else a,'a').write('x\\n');"
                "n=sum(open(f).read().count('x') for f in (a,b) if os.path.exists(f));sys.exit(%s)" %
                (marker, other, "1 if n==1 else 0" if fail_first else "0"))
        return f'"{PY}" -c "{code}"'
    code = ("import sys;p=r'%s';open(p,'a').write('x\\n');n=open(p).read().count('x');sys.exit(%s)" %
            (marker, "1 if n==1 else 0" if fail_first else "0"))
    return f'"{PY}" -c "{code}"'


def project(engine: Path, label: str, spec: List[Tuple[str, bool]], files: Optional[Dict[str, str]] = None,
            targeted: bool = False) -> Project:
    return Project(engine, label, spec, files or {"app.py": "print('hello')\n"}, targeted)


def projected(executions: Dict[str, int]) -> Optional[float]:
    duration = estimate_duration()
    return round(executions.get("unit", 0) * duration, 1) if duration is not None else None


def has_option(engine: Path, command: str, option: str) -> bool:
    from workflow import build_parser
    parser = build_parser()
    sub = next(a for a in parser._actions if getattr(a, "choices", None))
    target = getattr(sub, "choices").get(command)
    return bool(target and any(option in a.option_strings for a in target._actions))


# ------------------------------------------------------------------------------------------------ scenarios

def sc1_incident(engine: Path) -> Dict[str, Any]:
    """The F2.5.1 incident: runs at changing code, then the move to AUDIT after a last test fix."""
    started = time.monotonic()
    p = project(engine, "sc1", [("unit", True), ("privacy", False)])
    try:
        task = "incident"
        p.to_testing(task)
        p.must("run", task, "privacy")
        p.call("run", task, "unit")                       # fails at the first code (as in the incident)
        p.write("app.py", "FAVORITES = set()\nFAVORITES.add(1)\nprint('hello')\n")   # review fix
        p.must("run", task, "unit")
        p.must("run", task, "privacy")
        p.write("tests_extra.py", "def test_ok():\n    assert True\n")                  # four-line test fix
        p.must("run", task, "unit")
        p.must("run", task, "privacy")
        rows = ["| AC-1 | Passed | check:unit |", "| EC-1 | Passed | check:unit |",
                "| DW-1 | Passed | inspection of app.py |", "| DW-2 | Passed | check:privacy |"]
        p.write_rows(task, rows)
        reauthored = 0
        refusal = ""
        code, text = p.call("stage", task, "AUDIT")
        reached = code == 0
        if not reached:
            refusal = text.strip().splitlines()[-1][:300] if text.strip() else ""
            token = f"confirmed-at:{p.fingerprint()[:10]}"
            tokens = "token" in text or "confirmed-at" in text
            if tokens:                                    # the candidate names the rows and the token to add
                edited = [r.replace("inspection of app.py", f"inspection of app.py {token}") for r in rows]
                reauthored = sum(1 for a, b in zip(rows, edited) if a != b)
                _replace_rows(p, task, rows, edited)
                code, text = p.call("stage", task, "AUDIT")
                reached = code == 0
            else:                                         # the baseline: through FIXING and TESTING again
                p.must("stage", task, "FIXING", "--reason", "evidence inputs changed")
                p.must("stage", task, "TESTING", "--reason", "re-enter testing to recapture the evidence context")
                if "check:unit" not in p.rows_text(task) and len(p.matrix_rows(task)) == 0:
                    reauthored = len(rows)
                    p.write_rows(task, rows)
                missing = [c for c in ("unit", "privacy") if c not in p.check_table_ids(task)]
                for check in missing:                     # the table is written only by `run`: rerun to restore it
                    p.must("run", task, check)
                code, text = p.call("stage", task, "AUDIT")
                reached = code == 0
        executions = {str(c["id"]): p.runs(str(c["id"])) for c in p.checks}
        return {"scenario": "SC-1", "name": "F2.5.1 incident replay", "executions": executions,
                "unit_executions": executions["unit"], "stage_cycles": p.cycles(task), "rows_reauthored": reauthored,
                "check_table_rows_after": len(p.check_table_ids(task)), "reached_audit": reached,
                "first_refusal": refusal, "elapsed_seconds": round(time.monotonic() - started, 2),
                "projected_seconds_estimate": projected(executions)}
    finally:
        p.close()


def _replace_rows(p: Project, task: str, old: List[str], new: List[str]) -> None:
    text = p.rows_text(task)
    for a, b in zip(old, new):
        text = text.replace(a, b)
    p.task_file(task, "verification.md").write_text(text, encoding="utf-8")


def sc2_scoped(engine: Path) -> Dict[str, Any]:
    """FlutterOps case: five required checks, a documentation edit, then a source edit."""
    started = time.monotonic()
    files = {"app.py": "print('hello')\n", "lib/main.dart": "void main() {}\n", "lib/l10n/en.arb": "{\"a\": \"A\"}\n",
             "test/main_test.dart": "void main() {}\n", "pubspec.yaml": "name: demo\n", "HANDOVER.md": "# Handover\n",
             "docs/notes.md": "# Notes\n"}
    names = [("analyze", False), ("unit", False), ("build", False), ("l10n", False), ("docs", False)]
    p = project(engine, "sc2", names, files)
    try:
        task = "flutterops"
        scopes = {"analyze": "lib/**,pubspec.yaml", "unit": "lib/**,test/**,pubspec.yaml", "build": "lib/**,pubspec.yaml",
                  "l10n": "lib/l10n/**", "docs": "HANDOVER.md,docs/**"}
        declared = False
        if has_option(engine, "init", "--depends-on"):
            args = ["--update"]
            for check, patterns in scopes.items():
                args += ["--depends-on", f"{check}={patterns}"]
            code, text = p.call("init", *args, "--evidence", "Owner: these are the dependencies of each check")
            declared = code == 0
            if declared:
                p.call("trust")  # nothing to confirm: the confirmation double accepts every command
        p.to_testing(task)
        for check, _ in names:
            p.must("run", task, check)
        before = p.total_runs()

        def rerun_stale() -> List[str]:
            stale = p.stale_required(task)
            for check in stale:
                p.must("run", task, check)
            return stale

        p.write("HANDOVER.md", "# Handover\n\nUpdated.\n")
        p.write("docs/verification-note.md", "# Verification note\n")
        doc_stale = rerun_stale()
        after_docs = p.total_runs() - before
        before = p.total_runs()
        p.write("lib/main.dart", "void main() { print(1); }\n")
        src_stale = rerun_stale()
        after_source = p.total_runs() - before
        return {"scenario": "SC-2", "name": "FlutterOps five scoped checks", "scopes_declared": declared,
                "initial_executions": len(names), "after_documentation_edit": {"stale": doc_stale, "executions": after_docs},
                "after_source_edit": {"stale": src_stale, "executions": after_source},
                "stage_cycles": p.cycles(task), "elapsed_seconds": round(time.monotonic() - started, 2)}
    finally:
        p.close()


def sc3_three_tasks(engine: Path) -> Dict[str, Any]:
    """Three tasks closing at one fingerprint: one check, three tasks."""
    started = time.monotonic()
    p = project(engine, "sc3", [("unit", False)])
    try:
        tasks = ["alpha", "beta", "gamma"]
        # Each task is brought to TESTING at its own point in the same checkout; the code is identical afterwards.
        for task in tasks:
            p.to_testing(task, title=f"Saved favorites {task}")
            p.write("app.py", "FAVORITES = set()\nprint('hello')\n")
        shared = has_option(engine, "run", "--also")
        if shared:
            p.must("run", tasks[0], "unit", "--also", ",".join(tasks[1:]))
        else:
            for task in tasks:
                p.must("run", task, "unit")
        fresh = {task: p.stale_required(task) == [] for task in tasks}
        executions = {"unit": p.runs("unit")}
        return {"scenario": "SC-3", "name": "three tasks at one fingerprint", "shared_run_available": shared,
                "tasks": len(tasks), "executions": executions, "unit_executions": executions["unit"],
                "tasks_fresh": fresh, "elapsed_seconds": round(time.monotonic() - started, 2),
                "projected_seconds_estimate": projected(executions)}
    finally:
        p.close()


def component_report(p: Project, task: str) -> Dict[str, Any]:
    """The combined context digest and, where the engine stores them, each component."""
    from aidw import api
    from aidw.core import gates
    root, cfg, state = api._task(p.repo, task)
    report: Dict[str, Any] = {"combined": gates.matrix_context(root, state, cfg)[:10]}
    components = getattr(gates, "context_components", None)
    if components:
        report["components"] = {k: str(v)[:10] for k, v in components(root, state, cfg).items()}
    return report


def sc4_merged_task(engine: Path) -> Dict[str, Any]:
    """A task whose branch is merged onto a new base, and a worktree move: what changes, and what that costs."""
    started = time.monotonic()
    p = project(engine, "sc4", [("unit", False), ("privacy", False)], {"app.py": "print('hello')\n", "README.md": "# Demo\n"})
    try:
        task = "merged"
        p.to_testing(task)
        p.must("run", task, "unit")
        p.must("run", task, "privacy")
        p.git("add", "-A")
        p.git("commit", "-q", "-m", "task work")
        rows = ["| AC-1 | Passed | check:unit |", "| EC-1 | Passed | check:unit |",
                "| DW-1 | Passed | inspection of app.py |", "| DW-2 | Passed | check:privacy |"]
        p.write_rows(task, rows)
        before = component_report(p, task)
        # A real worktree of the same commit: the code is the same, only the location differs.
        moved = p.root_dir / "moved"
        p.git("worktree", "add", "-q", "--detach", str(moved), "HEAD")
        subprocess.run(["rm", "-rf", str(moved / ".ai-dev-workflow")], check=True)
        shutil.copytree(p.repo / ".ai-dev-workflow", moved / ".ai-dev-workflow")
        from aidw.infra.gitutil import code_fingerprint
        worktree_same = code_fingerprint(moved) == p.fingerprint()
        p.git("worktree", "remove", "--force", str(moved))
        # A merge onto a new base: another commit lands on an unrelated file.
        upstream = p.root_dir / "upstream"
        p.git("worktree", "add", "-q", "-b", "upstream", str(upstream), "HEAD~1")
        (upstream / "README.md").write_text("# Demo\n\nUpstream change.\n", encoding="utf-8")
        p.git("commit", "-q", "-am", "upstream change", cwd=upstream)
        p.git("worktree", "remove", "--force", str(upstream))
        p.git("merge", "-q", "--no-edit", "upstream")
        after = component_report(p, task)
        executions_before = p.total_runs()
        code, text = p.call("stage", task, "AUDIT")
        first = text.strip().splitlines()[-1][:300] if text.strip() else ""
        reauthored = 0
        if code != 0:
            stale = p.stale_required(task)
            for check in stale:
                p.must("run", task, check)
            code, text = p.call("stage", task, "AUDIT")
            if code != 0 and ("confirmed-at" in text or "token" in text):
                token = f"confirmed-at:{p.fingerprint()[:10]}"
                edited = [r.replace("inspection of app.py", f"inspection of app.py {token}") for r in rows]
                reauthored = sum(1 for a, b in zip(rows, edited) if a != b)
                _replace_rows(p, task, rows, edited)
                code, text = p.call("stage", task, "AUDIT")
            if code != 0:
                p.must("stage", task, "FIXING", "--reason", "merged onto a new base")
                p.must("stage", task, "TESTING", "--reason", "re-enter testing to recapture the evidence context")
                if not p.matrix_rows(task):
                    reauthored = len(rows)
                    p.write_rows(task, rows)
                for check in [str(c["id"]) for c in p.checks if c["id"] not in p.check_table_ids(task)]:
                    p.must("run", task, check)
                code, text = p.call("stage", task, "AUDIT")
        return {"scenario": "SC-4", "name": "merged task and worktree move", "context_before": before,
                "context_after_merge": after, "worktree_move_changes_code_identity": not worktree_same,
                "merge_changes_context": before["combined"] != after["combined"], "first_refusal": first,
                "executions_after_merge": p.total_runs() - executions_before, "stage_cycles": p.cycles(task),
                "rows_reauthored": reauthored, "reached_audit": code == 0,
                "elapsed_seconds": round(time.monotonic() - started, 2)}
    finally:
        p.close()


def sc5_adr_benchmark(engine: Path) -> Dict[str, Any]:
    """The evaluation cost of an approved plan that cites 64 ADRs, cold and warm, in two scope configurations."""
    started = time.monotonic()
    results: Dict[str, Any] = {}
    for configuration in ("4 set scopes", "64 single scopes"):
        p = project(engine, "sc5", [("unit", False)])
        try:
            from aidw import api
            from aidw.core import decisions
            from aidw.core import generic_approvals as approvals
            from aidw.core.gates import approval_status
            read_only: Any
            try:
                from aidw.core.eval_context import read_only_evaluation as read_only
            except ImportError:
                read_only = contextlib.nullcontext
            from aidw.store.engineering import EngineeringStore
            root = p.repo.resolve()
            store = EngineeringStore(root)
            ids: List[str] = []
            for n in range(64):
                record = decisions.write(store, {
                    "alternatives": [{"name": "Keep", "advantages": "None", "disadvantages": "Harder to test",
                                      "cost": "Low", "complexity": "Low", "risk": "Low"},
                                     {"name": "Split", "advantages": "Clear boundaries", "disadvantages": "One step",
                                      "cost": "Medium", "complexity": "Medium", "risk": "Medium"}],
                    "criteria": [{"name": "Testability"}], "tradeoffs": "Boundaries against effort.",
                    "impact": "Two modules change.", "reversibility": "Reversible within one release.",
                    "recommendation": {"choice": "Split", "reasons": ["Modules are tested separately."]},
                    "consequences": "Imports move.", "claims": [{"text": "Two callers.", "type": "fact",
                                                                 "source": "repository search"}],
                    "slug": f"benchmark-{n}", "title": f"Decision {n}", "problem": "Which structure?"})
                record = decisions.classify(store, record["id"], record["revision"], "consequential",
                                            tests=["crosses-components"], reason="Two components change.")
                record = decisions.set_status(store, record["id"], record["revision"], "proposed")
                ids.append(record["id"])
            groups = [ids[i::4] for i in range(4)] if configuration == "4 set scopes" else [[i] for i in ids]
            for index, group in enumerate(groups):
                scope = f"set:group{index}" if configuration == "4 set scopes" else f"single:decision:{group[0]}"
                targets = [f"decision:{i}" for i in group] if configuration == "4 set scopes" else []
                review = approvals.prepare(root, scope, targets)
                approvals.confirm(root, review, review.token, evidence="Owner: approved exactly this scope")
            task = "benchmark"
            p.must("new", task, "--title", "Benchmark", "--invocation", "/ai-dev-workflow measure")
            p.must("discover", task, "--inspected", "app.py", "--summary", "Benchmark.")
            p.must("stage", task, "DEPENDENCIES")
            p.task_file(task, "dependencies.md").write_text("# Dependencies\n\nNo dependencies identified — local.\n",
                                                            encoding="utf-8")
            p.must("stage", task, "SPECIFICATION")
            p.task_file(task, "spec.md").write_text(SPEC, encoding="utf-8")
            p.must("review", task, "--map", "REQ-1=AC-1", "--map", "REQ-2=test:favorites list test",
                   "--pass", "J1", "--pass", "J2", "--pass", "J3", "--pass", "J4", "--note", "J3=No new structures.")
            p.must("stage", task, "SPEC_APPROVAL")
            p.must("approve", task, "spec", "--evidence", "Approve spec v1")
            cited = "Follow " + ", ".join(ids) + " for the favorites store."
            p.task_file(task, "plan.md").write_text(PLAN.replace("None — single-module change.", cited), encoding="utf-8")
            p.must("stage", task, "PLAN_APPROVAL")
            p.must("approve", task, "plan", "--evidence", "Plan approved, go ahead")
            if os.environ.get("AIDW_PROFILE"):
                import cProfile
                import pstats
                _, _, state = api._task(root, task)
                profiler = cProfile.Profile()
                with read_only():
                    profiler.runcall(approval_status, root, state, "plan")
                pstats.Stats(profiler, stream=sys.stderr).sort_stats("tottime").print_stats(14)
                profiler = cProfile.Profile()
                profiler.runcall(p.call, "status", task)
                pstats.Stats(profiler, stream=sys.stderr).sort_stats("cumulative").print_stats(40)
            samples: List[float] = []
            status_samples: List[float] = []
            for _ in range(6):
                _, _, state = api._task(root, task)
                tick = time.perf_counter()
                with read_only():       # one read-only invocation; the base engine has no evaluation context
                    approval_status(root, state, "plan")
                samples.append(time.perf_counter() - tick)
                tick = time.perf_counter()
                p.call("status", task)
                status_samples.append(time.perf_counter() - tick)
            results[configuration] = {
                "approval_status_cold_seconds": round(samples[0], 3),
                "approval_status_warm_median_seconds": round(statistics.median(samples[1:]), 3),
                "status_cold_seconds": round(status_samples[0], 3),
                "status_warm_median_seconds": round(statistics.median(status_samples[1:]), 3)}
        finally:
            p.close()
    return {"scenario": "SC-5", "name": "64-ADR evaluation benchmark", "adrs": 64, "configurations": results,
            "objective_warm_seconds": 1.0, "elapsed_seconds": round(time.monotonic() - started, 2)}


def _to_audit(p: Project, task: str, rows: List[str]) -> Tuple[bool, int, str]:
    """Write the rows and move to AUDIT, following the engine's own refusal text (a token on judgment rows) when it asks."""
    p.write_rows(task, rows)
    code, text = p.call("stage", task, "AUDIT")
    if code == 0:
        return True, 0, ""
    refusal = text.strip().splitlines()[-1][:300] if text.strip() else ""
    if "token" in text or "confirmed-at" in text:
        token = f"confirmed-at:{p.fingerprint()[:10]}"
        edited = [r.replace("inspection of app.py", f"inspection of app.py {token}") for r in rows]
        _replace_rows(p, task, rows, edited)
        code, _ = p.call("stage", task, "AUDIT")
        return code == 0, sum(1 for a, b in zip(rows, edited) if a != b), refusal
    return False, 0, refusal


def _iso(value: str) -> float:
    from datetime import datetime
    return datetime.strptime(value.replace("Z", "+0000"), "%Y-%m-%dT%H:%M:%S%z").timestamp()


def actual_figures(repo: Path, tasks: List[str]) -> Dict[str, Any]:
    """ACTUAL project figures read from the recorded results of real tasks (never synthetic, never projected): full
    executions (the run that executed; copies recorded in other tasks by a shared run are not counted), targeted
    executions (supplemental runs), the recorded duration of each full execution and the elapsed time between the
    first and the last recorded result."""
    figures: Dict[str, Any] = {}
    for task in tasks:
        path = repo / ".ai-dev-workflow" / "tasks" / task / "state.json"
        if not path.is_file():
            figures[task] = {"available": False}
            continue
        state = json.loads(path.read_text(encoding="utf-8"))
        results = [e for e in state.get("checks", []) if isinstance(e, dict) and e.get("kind", "result") == "result"
                   and isinstance(e.get("duration_s"), (int, float)) and e.get("at")]
        executed = [e for e in results if (e.get("shared_execution") or {}).get("origin", task) == task]
        full = [e for e in executed if not e.get("supplemental")]
        targeted = [e for e in executed if e.get("supplemental")]
        stamps = sorted(_iso(e["at"]) for e in executed)
        figures[task] = {"available": True, "full_executions": len(full), "targeted_executions": len(targeted),
                         "full_durations_s": [round(float(e["duration_s"]), 1) for e in full],
                         "targeted_durations_s": [round(float(e["duration_s"]), 1) for e in targeted],
                         "full_seconds_total": round(sum(float(e["duration_s"]) for e in full), 1),
                         "elapsed_verification_seconds": round(stamps[-1] - stamps[0], 1) if len(stamps) > 1 else 0.0,
                         "first_result_at": min((e["at"] for e in executed), default=None),
                         "last_result_at": max((e["at"] for e in executed), default=None),
                         "note": "recorded in state.json; this window includes review and correction time between runs"}
    return figures


ACTUAL: Dict[str, Any] = {"repo": None, "tasks": []}


def sc6_ordered(engine: Path) -> Dict[str, Any]:
    """The incident replayed twice on stub checks: (a) a full run of every required check at every code change, (b) the
    cost-ordered procedure: targeted runs while code changes, one full run of each required check at the last change.
    Synthetic figures (counted by stub markers in throw-away repositories) and actual project figures (read from the
    recorded results of real tasks) are reported in separate parts and never added together."""
    started = time.monotonic()
    rows = ["| AC-1 | Passed | check:unit |", "| EC-1 | Passed | check:unit |",
            "| DW-1 | Passed | inspection of app.py |", "| DW-2 | Passed | check:privacy |"]
    runs: Dict[str, Dict[str, Any]] = {}

    p = project(engine, "sc6-full", [("unit", True), ("privacy", False)], targeted=True)
    try:
        t0 = time.monotonic()
        task = "incident"
        p.to_testing(task)
        for change in (None, "FAVORITES = set()\nFAVORITES.add(1)\nprint('hello')\n", "tests_extra.py"):
            if change == "tests_extra.py":
                p.write("tests_extra.py", "def test_ok():\n    assert True\n")
            elif change:
                p.write("app.py", change)
            if change == "tests_extra.py" and "unit" not in p.stale_required(task):
                raise AssertionError("SC-6: a prior passing full unit result survived a code edit as fresh")
            p.call("run", task, "unit")
            p.must("run", task, "privacy")
        reached, reauthored, _ = _to_audit(p, task, rows)
        runs["full_every_change"] = {"unit_full": p.runs("unit"), "privacy_full": p.runs("privacy"), "unit_targeted": 0,
                                     "full_total": p.runs("unit") + p.runs("privacy"), "targeted_total": 0,
                                     "reached_audit": reached, "rows_reauthored": reauthored,
                                     "elapsed_seconds": round(time.monotonic() - t0, 2)}
    finally:
        p.close()

    p = project(engine, "sc6-ordered", [("unit", True), ("privacy", False)], targeted=True)
    try:
        t0 = time.monotonic()
        task = "incident"
        p.to_testing(task)
        p.call("run", task, "unit", "tests_extra.py")                       # targeted: the first failure is found cheaply
        p.write("app.py", "FAVORITES = set()\nFAVORITES.add(1)\nprint('hello')\n")   # review fix
        p.must("run", task, "unit", "tests_extra.py")
        p.write("tests_extra.py", "def test_ok():\n    assert True\n")                  # four-line test fix
        p.must("run", task, "unit", "tests_extra.py")
        stale_before_full = p.stale_required(task)
        if "unit" not in stale_before_full:
            raise AssertionError("SC-6: targeted results satisfied a required full check")
        p.must("run", task, "unit")                                          # one final full run of each required check
        p.must("run", task, "privacy")
        reached, reauthored, _ = _to_audit(p, task, rows)
        fresh_at_audit = not p.stale_required(task)
        if not reached or not fresh_at_audit:
            raise AssertionError("SC-6: the final full run did not leave the required checks fresh at audit")
        runs["ordered"] = {"required_checks_outstanding_after_targeted": stale_before_full,
                           "unit_full": p.runs("unit"), "privacy_full": p.runs("privacy"),
                           "unit_targeted": p.targeted_runs("unit"),
                           "full_total": p.runs("unit") + p.runs("privacy"), "targeted_total": p.targeted_runs("unit"),
                           "reached_audit": reached, "rows_reauthored": reauthored,
                           "required_checks_fresh_at_audit": fresh_at_audit,
                           "elapsed_seconds": round(time.monotonic() - t0, 2)}
    finally:
        p.close()

    base, ordered = runs["full_every_change"], runs["ordered"]
    avoided = base["unit_full"] - ordered["unit_full"]
    duration = estimate_duration()
    return {"scenario": "SC-6", "name": "cost-ordered verification of the F2.5.1 incident replay",
            "synthetic_scenario": {
                "label": "SYNTHETIC: stub-check executions counted by markers in throw-away repositories; not project runs",
                "procedures": runs,
                "full_execution_reduction_percent": round(100.0 * (base["full_total"] - ordered["full_total"]) /
                                                          base["full_total"], 1) if base["full_total"] else None},
            "projected_estimate": {
                "label": "ESTIMATE, not a measurement: avoided full unit executions times the F2.5.1 incident duration",
                "avoided_full_unit_executions": avoided, "seconds_per_unit_run": duration,
                "estimated_seconds_saved": round(avoided * duration, 1) if duration is not None else None,
                "note": "targeted run durations are unknown and are not subtracted"},
            "actual_project": {
                "label": "ACTUAL: recorded results in state.json of real tasks; independent of the synthetic part",
                "tasks": actual_figures(Path(ACTUAL["repo"]), ACTUAL["tasks"]) if ACTUAL["repo"] and ACTUAL["tasks"]
                else "not requested (pass --actual-repo and --actual-tasks)"},
            "ai_consumption": "not measured: the engine does not measure model usage",
            "elapsed_seconds": round(time.monotonic() - started, 2)}


SCENARIOS = {"SC-1": sc1_incident, "SC-2": sc2_scoped, "SC-3": sc3_three_tasks, "SC-4": sc4_merged_task,
             "SC-5": sc5_adr_benchmark, "SC-6": sc6_ordered}


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--engine", required=True, help="Path to the engine's scripts folder (skills/ai-dev-workflow/scripts).")
    parser.add_argument("--scenarios", default=",".join(SCENARIOS), help="Comma-separated scenario ids.")
    parser.add_argument("--output", help="Also write the JSON to this file.")
    parser.add_argument("--actual-repo", help="SC-6: project whose recorded task results give the ACTUAL figures.")
    parser.add_argument("--actual-tasks", default="", help="SC-6: comma-separated task ids in --actual-repo.")
    args = parser.parse_args(argv)
    ACTUAL["repo"] = args.actual_repo
    ACTUAL["tasks"] = [s.strip() for s in args.actual_tasks.split(",") if s.strip()]
    engine = Path(args.engine).resolve()
    if not (engine / "workflow.py").is_file():
        parser.error(f"{engine} has no workflow.py")
    sys.path.insert(0, str(engine))
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    sys.dont_write_bytecode = True
    import aidw
    commit = subprocess.run(["git", "-C", str(engine), "rev-parse", "--short", "HEAD"], capture_output=True,
                            text=True).stdout.strip()
    report: Dict[str, Any] = {"engine_commit": commit, "engine_version": aidw.__version__,
                              "machine": platform.platform(), "python": platform.python_version(),
                              "estimate_basis": "projected seconds multiply executions by the F2.5.1 incident duration "
                                                "recorded in the original task state and are given only for the unit check; "
                                                "the estimate is unavailable if the source record is absent",
                              "scenarios": {}}
    for name in [s.strip() for s in args.scenarios.split(",") if s.strip()]:
        if name not in SCENARIOS:
            parser.error(f"unknown scenario {name}")
        try:
            report["scenarios"][name] = SCENARIOS[name](engine)
        except Exception as exc:  # a scenario that cannot run is reported, never hidden
            report["scenarios"][name] = {"scenario": name, "error": f"{type(exc).__name__}: {exc}"}
    text = json.dumps(report, indent=2)
    print(text)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
