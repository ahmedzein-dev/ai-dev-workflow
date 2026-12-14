"""Opt-in diagnostics for the configured serial unittest command. Never serialize arguments or paths."""
import hashlib
import os
import sys
import tempfile

COMMANDS = frozenset("add cat-file check-ignore checkout clone commit commit-tree config diff hash-object init "
                     "ls-files ls-tree merge-base merge-file remote rev-list rev-parse show status update-index "
                     "worktree".split())
BUILD = {"setUp", "setUpClass", "to_implementation", "to_testing", "_context", "setup_scoped", "setup_tasks",
         "_scoped", "_setup_evidence", "use_seed", "_clean_repository", "_prepare_workspace", "_build_tasks",
         "to_specification", "implement_and_test", "first_audit", "second_round", "build"}
PHASES = {"_shared_context", "_record_shared_entry", "run_shared", "run_check", "validate", "_evaluate_close",
          "_close_with_metrics", "stage", "_write_approval", "preflight", "step", "status", "change_set",
          "_attribute_changes", "context_capture", "init_project", "new_task", "review", "resume", "outcome",
          "_review_with_baseline", "audit_context", "matrix_problems", "approve", "acquire", "apply_commit_mode"}


def install(directory):
    fd, _ = tempfile.mkstemp(dir=directory, prefix="operations-", suffix=".tsv")
    count = 0

    def inspect(event, args):
        nonlocal count
        if event != "subprocess.Popen" or count >= 100000:
            return
        command, argv = args[:2]
        if (not isinstance(command, str) or os.path.basename(command) not in ("git", "git.exe")
                or not isinstance(argv, (tuple, list))):
            return
        count += 1
        op = next((w for w in argv[1:] if isinstance(w, str) and w in COMMANDS), "unknown")
        if op == "rev-parse":
            op += ":root" if "--show-toplevel" in argv else ":other"
        if op == "ls-files":
            op += ":index" if "-sv" in argv or "-s" in argv else ":other"
        frames = []
        frame = sys._getframe(1)
        for _ in range(80):
            if not frame:
                break
            frames.append(frame.f_code.co_name)
            frame = frame.f_back
        phase = next((f for f in frames if f in PHASES), "unresolved")
        if phase == "unresolved":
            # Keep the same role and origin vocabulary. A generator's caller is often
            # the only named command visible before its decorated body starts.
            phase = next((f for f in frames if f.startswith("cmd_") or f in {
                "require_task", "_resume_in_workspace", "adr_validity", "_prepare", "_confirm",
                "depth_status", "freshness", "discover_project", "project_files", "inspect_profiles",
                "commit_mode_applied", "save_active", "authority", "_revision_input",
            }), "unresolved")
        case = next((f for f in frames if f.startswith("test_")), "")
        token = hashlib.sha256(case.encode()).hexdigest()[:16] if case else "-"
        site = hashlib.sha256("|".join(frames[:16]).encode()).hexdigest()[:16]
        if "_find_repo" in frames:
            role = "nested-binding" if (frames.count("_root") > 1 or "bind_worktree" in frames or
                                            "validate" in frames or "_shared_context" in frames) else "workspace-binding"
        elif "require_private" in frames or "effectively_ignored" in frames:
            role = "visibility"
        elif "validate" in frames and "code_snapshot" in frames:
            role = "publication"
        elif "snapshot_with_changes" in frames or "worktree_changes" in frames:
            role = "source"
        elif "invoke" in frames:
            role = "provenance-or-inventory"
        else:
            role = "direct-test"
        origin = "fixture" if BUILD.intersection(frames) else "case"
        os.write(fd, f"{count}\t{op}\t{origin}\t{role}\t{phase}\t{token}\t{site}\n".encode("ascii"))

    sys.addaudithook(inspect)
    observe_serial(directory)


def origins(cases):
    """Return only relative paths. Reject tests or an engine loaded from another checkout."""
    from pathlib import Path
    root = Path.cwd().resolve()
    names = {type(case).__module__ for case in cases}
    names.update(name for name in sys.modules if name in ("helpers", "workflow", "aidw") or name.startswith("aidw."))
    result = {}
    for name in sorted(names):
        path = Path(sys.modules[name].__file__).resolve()
        expected = root / "skills/ai-dev-workflow/scripts" if name in ("workflow", "aidw") or name.startswith("aidw.") else root / "tests"
        if expected not in path.parents:
            raise RuntimeError("Verification import outside the selected checkout")
        result[name] = path.relative_to(root).as_posix()
    return result


def observe_serial(directory):
    """Observe the first outer result only. Never alter verdicts, ordering or the nested mutation runner."""
    import json
    import time
    import unittest
    from pathlib import Path
    if sys.argv[1:] != ["discover", "-s", "tests"]:
        return
    original = unittest.TextTestRunner._makeResult

    def make(runner):
        unittest.TextTestRunner._makeResult = original
        result = original(runner)
        start, stop, finish = result.startTest, result.stopTest, result.stopTestRun
        times = {}
        classes = {}
        at = 0.0

        def entered(case):
            nonlocal at
            classes.setdefault(type(case).__module__, case)
            at = time.monotonic()
            start(case)

        def left(case):
            stop(case)
            if case.id() in times:
                raise RuntimeError("Duplicate serial test ID")
            times[case.id()] = time.monotonic() - at

        def complete():
            finish()
            data = {"seconds_by_case": times, "origins": origins(classes.values()),
                    "skips": [(c.id(), reason) for c, reason in result.skipped],
                    "failures": [c.id() for c, _ in result.failures + result.errors],
                    "expected_failures": [c.id() for c, _ in result.expectedFailures],
                    "unexpected_successes": [c.id() for c in result.unexpectedSuccesses]}
            with (Path(directory) / "verdicts.json").open("x") as out:
                json.dump(data, out)

        result.startTest, result.stopTest, result.stopTestRun = entered, left, complete
        return result

    unittest.TextTestRunner._makeResult = make
