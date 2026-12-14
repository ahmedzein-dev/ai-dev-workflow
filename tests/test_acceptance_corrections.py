"""F2.5.3 acceptance corrections (task evidence-validity-corrections-f2-5-3): FR-1 snapshot memoization, FR-2 scope
removal, FR-3 command binding, FR-4 supplemental newer-result detection, FR-6 table check, FR-7 timeout advisory."""
from __future__ import annotations

import json
import pathlib
import tempfile
import unittest
from unittest import mock

from helpers import PY
from test_scoped_freshness import ScopedCase  # noqa: F401  (puts the engine on the path)
from test_shared_run import SharedCase
from aidw import api
from aidw.core import eval_context as ctx
from aidw.core import checks as checks_core
from aidw.core import gates
from aidw.core import scope as scope_core
from aidw.infra import gitutil
from aidw.store.lock import locked_records


class SnapshotMemoTest(ScopedCase):
    """FR-1, EC-1 to EC-4, AC-1."""

    def setUp(self):
        super().setUp()
        self.write("lib/a.dart", "a\n")

    def counted(self):
        return mock.patch.object(gitutil, "snapshot_with_changes", wraps=gitutil.snapshot_with_changes)

    def test_repeated_reads_in_one_evaluation_take_one_snapshot_and_a_copy_is_returned(self):
        with self.counted() as spy, ctx.read_only_evaluation():
            first = gitutil.read_snapshot(self.repo)
            first["lib/a.dart"] = "tampered"                     # EC-4: a caller cannot change the memo
            second = gitutil.read_snapshot(self.repo)
            gitutil.read_fingerprint(self.repo)
            self.assertEqual(1, spy.call_count)
            self.assertNotEqual("tampered", second["lib/a.dart"])

    def test_outside_an_evaluation_every_read_is_fresh(self):
        with self.counted() as spy:
            gitutil.read_snapshot(self.repo)
            gitutil.read_snapshot(self.repo)
            self.assertEqual(2, spy.call_count)

    def test_a_change_between_invocations_is_seen_and_a_change_during_one_is_not_until_the_next(self):
        with ctx.read_only_evaluation():
            before = gitutil.read_fingerprint(self.repo)
            self.write("lib/a.dart", "changed during the invocation\n")      # EC-2
            self.assertEqual(before, gitutil.read_fingerprint(self.repo))
        with ctx.read_only_evaluation():                                    # EC-1: the next invocation sees it
            self.assertNotEqual(before, gitutil.read_fingerprint(self.repo))

    def test_a_mutating_boundary_inside_an_evaluation_never_receives_the_memo(self):  # EC-3
        with ctx.read_only_evaluation():
            before = gitutil.read_fingerprint(self.repo)
            self.write("lib/a.dart", "changed before the write boundary\n")
            with locked_records(self.repo, ["favorites"]):
                self.assertNotEqual(before, gitutil.read_fingerprint(self.repo))  # mutation-witness

    def test_status_takes_the_snapshot_once_and_writes_nothing(self):
        self.setup_scoped(declare=False)
        before = (self.task / "state.json").read_bytes()
        with self.counted() as spy:
            api.status(repo=self.repo, task="favorites")
        self.assertEqual(1, spy.call_count)
        self.assertEqual(before, (self.task / "state.json").read_bytes())


    def test_hook_prompt_reuses_one_snapshot_per_invocation(self):
        self.setup_scoped(declare=False)
        import argparse
        import contextlib
        import io
        from aidw.agents import claude_hooks
        raw = json.dumps({"cwd": str(self.repo)})
        before = (self.task / "state.json").read_bytes()
        output = io.StringIO()
        with self.counted() as spy, mock.patch.object(claude_hooks.sys, "stdin", io.StringIO(raw)), contextlib.redirect_stdout(output):
            self.assertEqual(0, claude_hooks.cmd_hook(argparse.Namespace(name="claude-prompt")))
        self.assertIn("Active task 'favorites'", output.getvalue())
        self.assertEqual(1, spy.call_count)
        self.assertEqual(before, (self.task / "state.json").read_bytes())


class CommandBindingTest(ScopedCase):
    """FR-3, EC-9 to EC-12, AC-4."""

    def unit(self):
        cfg = self.config()
        return cfg, next(c for c in cfg["checks"] if c["id"] == "unit")

    def honored(self):
        cfg, check = self.unit()
        return gates.approved_declaration(cfg, check)

    def test_a_new_approval_records_the_command_digest_and_is_honored(self):
        self.setup_scoped()
        cfg, check = self.unit()
        self.assertEqual(scope_core.command_digest(check), cfg["setup"]["scope_approvals"]["unit"]["command_digest"])
        self.assertIsNotNone(self.honored()[0])
        self.assertEqual("fresh", self.freshness()["unit"])

    def test_a_command_change_drops_the_scope_and_changing_it_back_restores_it(self):
        self.setup_scoped()
        original = self.config()["checks"][0]["command"]
        cfg = self.config()
        cfg["checks"][0]["command"] = original + " -V"
        self.write_config(cfg)
        declaration, why = self.honored()
        self.assertIsNone(declaration)  # mutation-witness
        self.assertIn("command changed after the scope was approved", why)
        self.assertEqual("whole", gates.current_scope(self.repo, self.config(), self.config()["checks"][0], None, "f")["mode"])
        cfg["checks"][0]["command"] = original
        self.write_config(cfg)
        self.assertIsNotNone(self.honored()[0])

    def test_unrelated_changes_neither_invalidate_nor_need_renewal(self):
        self.setup_scoped()
        cfg = self.config()
        cfg["checks"][0].update({"name": "renamed unit", "timeout_s": 77, "accepts_args": True})
        cfg["checks"][1]["command"] += " --other"
        self.write_config(cfg)
        self.assertIsNotNone(self.honored()[0])
        self.assertEqual(scope_core.command_digest({"command": "a  b"}), scope_core.command_digest({"command": "a b"}))

    def test_a_legacy_record_is_never_honored_and_never_converted(self):
        self.setup_scoped()
        cfg = self.config()
        del cfg["setup"]["scope_approvals"]["unit"]["command_digest"]
        self.write_config(cfg)
        before = (self.repo / ".ai-dev-workflow" / "config.json").read_bytes()
        declaration, why = self.honored()
        self.assertIsNone(declaration)
        self.assertIn("legacy record", why)
        self.freshness()
        api.status(repo=self.repo, task="favorites")
        self.assertEqual(before, (self.repo / ".ai-dev-workflow" / "config.json").read_bytes())
        self.declare()                                   # re-approval with the owner's words records the binding
        self.assertIsNotNone(self.honored()[0])

    def test_windows_argument_difference_invalidates_the_old_binding(self):
        from aidw.core.command import split_command
        original = f'"{PY}" -V lib\\demo'
        changed = f'"{PY}" -V libdemo'
        self.assertEqual(split_command(original, windows=False), split_command(changed, windows=False))
        self.assertNotEqual(split_command(original, windows=True), split_command(changed, windows=True))
        self.setup_scoped()
        cfg, check = self.unit()
        check["command"] = original
        self.write_config(cfg)
        self.declare()
        self.assertIsNotNone(self.honored()[0])
        check["command"] = changed
        self.write_config(cfg)
        self.assertIsNone(self.honored()[0])

    def test_confirming_and_revoking_execution_trust_does_not_change_scope_approval(self):
        from test_trust import fingerprint
        # Revocation needs the confirmation issued for this exact checkout.
        self._scoped(None, True, None)
        self._gate.stop()  # Exercise the real trust gate against the fixture account only.
        self.wf("trust", "--revoke", "unit")
        approved = self.honored()
        self.assertIsNotNone(approved[0])
        before = (self.task / "state.json").read_bytes()
        self.wf("run", "favorites", "unit", expect=1)
        self.assertEqual(before, (self.task / "state.json").read_bytes())
        reviewed = self.wf("trust", "--check", "unit")
        self.wf("trust", "--check", "unit", "--confirm", fingerprint(reviewed),
                "--evidence", "Fixture authorization for this temporary project")
        self.wf("run", "favorites", "unit")
        self.wf("trust", "--revoke", "unit")
        self.assertEqual(approved, self.honored())
        self.wf("run", "favorites", "unit", expect=1)


class ScopeRemovalTest(ScopedCase):
    """FR-2, EC-5 to EC-8, EC-23, AC-2, AC-3."""

    def declared_with_environment(self):
        self.write(".tool-versions", "python 3.11.4\n")
        self.setup_scoped(declare=False)
        self.wf("init", "--update", "--depends-on", "unit=lib/**", "--toolchain", "unit=python", "--env", "unit=APP_MODE",
                "--evidence", "Owner: unit depends on lib, python and APP_MODE")

    def test_a_files_only_declaration_is_removed_without_owner_words(self):
        self.setup_scoped()
        out = self.wf("init", "--update", "--depends-on", "unit=")
        self.assertIn("Scope declaration removed for: unit", out)
        self.assertIn("never revived", out)
        cfg = self.config()
        self.assertNotIn("depends_on", cfg["checks"][0])
        self.assertNotIn("unit", cfg["setup"].get("scope_approvals", {}))
        self.assertIn("docs", cfg["setup"]["scope_approvals"])         # the other check is untouched
        self.assertEqual("stale", self.freshness()["unit"])             # the definition changed; never revived
        self.wf("run", "favorites", "unit")
        self.write("docs/note.md", "edited\n")                          # whole-repository scope now applies
        self.assertEqual("stale", self.freshness()["unit"])

    def test_removal_refusals_name_the_reason_and_record_nothing(self):
        self.setup_scoped()
        before = (self.repo / ".ai-dev-workflow" / "config.json").read_bytes()
        self.assertIn("Unknown check", self.wf("init", "--update", "--depends-on", "nope=", expect=1))
        self.assertIn("cannot be combined with items", self.wf("init", "--update", "--depends-on", "unit=",
                                                                 "--depends-on", "unit=lib/**", expect=1))
        self.assertIn("cannot be combined", self.wf("init", "--update", "--depends-on", "unit=", "--toolchain", "unit=python", "--evidence", "x", expect=1))
        self.assertIn("declares no toolchain", self.wf("init", "--update", "--toolchain", "unit=", "--evidence", "x", expect=1))
        self.assertEqual(before, (self.repo / ".ai-dev-workflow" / "config.json").read_bytes())
        self.wf("init", "--update", "--depends-on", "unit=")
        self.assertIn("no scope declaration", self.wf("init", "--update", "--depends-on", "unit=", expect=1))

    def test_removing_a_declaration_with_environment_inputs_needs_the_owners_words(self):  # EC-23
        self.declared_with_environment()
        out = self.wf("init", "--update", "--depends-on", "unit=", expect=1)
        self.assertIn("may weaken context verification", out)
        self.assertIn("toolchain: python", out)
        self.assertIn("depends_on", self.config()["checks"][0])
        self.wf("init", "--update", "--depends-on", "unit=", "--evidence", "Owner: drop unit scope and environment checks")
        cfg = self.config()
        self.assertNotIn("depends_on", cfg["checks"][0])
        self.assertEqual("Owner: drop unit scope and environment checks", cfg["setup"]["scope_removals"][0]["words"])
        self.assertEqual(["toolchain: python", "env: APP_MODE"], cfg["setup"]["scope_removals"][0]["dropped"])

    def test_removing_toolchain_or_env_needs_words_and_records_a_new_approval(self):  # EC-7
        self.declared_with_environment()
        self.assertIn("needs --evidence", self.wf("init", "--update", "--env", "unit=", expect=1))
        old = self.config()["setup"]["scope_approvals"]["unit"]
        self.wf("init", "--update", "--env", "unit=", "--evidence", "Owner: no env value needed")
        cfg = self.config()
        self.assertNotIn("env", cfg["checks"][0])
        self.assertEqual(["python"], cfg["checks"][0]["toolchain"])
        new = cfg["setup"]["scope_approvals"]["unit"]
        self.assertNotEqual(old["digest"], new["digest"])
        self.assertEqual("Owner: no env value needed", new["words"])
        self.assertIsNotNone(gates.approved_declaration(cfg, cfg["checks"][0])[0])


class ScopeModeTest(ScopedCase):
    """AC-18 mode check: a result recorded under one scope mode is never accepted under the other."""

    def test_a_scoped_result_is_not_accepted_once_the_scope_is_whole_again(self):
        self.setup_scoped()
        self.assertEqual("fresh", self.freshness()["unit"])
        cfg = self.config()
        del cfg["setup"]["scope_approvals"]["unit"]       # the declaration loses its approval: whole-repository scope
        self.write_config(cfg)
        self.assertEqual("stale", self.freshness()["unit"])  # mutation-witness


class OnceOnlyCounterTest(ScopedCase):
    """AC-18 once-only count: the same operation on the same identity is one record, however often it is written."""

    def test_writing_the_same_consumption_twice_adds_nothing(self):
        self.setup_scoped()
        self.write("README.md", "outside every declaration\n")
        root, cfg, state = api._task(self.repo, "favorites")
        api._write_consumption(root, cfg, state, "AUDIT")
        first = {k: set(v) for k, v in state["metrics"].items()}
        self.assertEqual(2, len(first["eliminated"]))
        api._write_consumption(root, cfg, state, "AUDIT")
        self.assertEqual(first, {k: set(v) for k, v in state["metrics"].items()})  # mutation-witness


class TableConsistencyTest(ScopedCase):
    """FR-6, EC-15, EC-16, EC-22, AC-7."""
    PLACEHOLDER = "<!-- aidw:checks:start -->\n_No checks recorded yet. Run `workflow.py run <task> <check>`._\n<!-- aidw:checks:end -->"

    def table_warnings(self):
        result = api.check_records(repo=self.repo, task="favorites")
        return [w for w in result["warnings"] if "check table" in w]

    def block(self) -> str:
        text = (self.task / "verification.md").read_text(encoding="utf-8")
        return text[text.index("<!-- aidw:checks:start -->"):text.index("<!-- aidw:checks:end -->")]

    def test_a_table_in_step_with_the_results_gives_no_warning(self):  # EC-16
        self.setup_scoped(declare=False)
        self.assertEqual([], self.table_warnings())

    def test_the_closed_task_shape_is_reported_without_editing_or_running_anything(self):  # EC-15
        import re
        self.setup_scoped(declare=False)
        path = self.task / "verification.md"
        path.write_text(re.sub(r"<!-- aidw:checks:start -->.*?<!-- aidw:checks:end -->", lambda _: self.PLACEHOLDER,
                               path.read_text(encoding="utf-8"), flags=re.S), encoding="utf-8")
        before_file, before_state = path.read_bytes(), (self.task / "state.json").read_bytes()
        warnings = self.table_warnings()
        self.assertEqual(1, len(warnings))
        self.assertIn("lacks the fresh result of: docs, unit", warnings[0])
        self.assertEqual((before_file, before_state), (path.read_bytes(), (self.task / "state.json").read_bytes()))

    def test_a_superseded_or_stale_row_is_named(self):
        self.setup_scoped(declare=False)
        self.write("app.py", "FAVORITES = set()\nprint('changed')\n")          # both results are stale now
        warnings = self.table_warnings()
        self.assertEqual(1, len(warnings))
        self.assertIn("no longer fresh for: docs, unit", warnings[0])
        self.wf("run", "favorites", "unit")                                    # unit is fresh again and in step
        self.assertEqual(["no longer fresh for: docs"], [w.split("verification.md shows a result that is ")[1] for w in self.table_warnings()])

    def test_a_definition_change_cycle_rebuilds_the_table_from_fresh_results_and_runs_nothing(self):  # EC-22
        self.setup_scoped(declare=False)
        cfg = self.config()
        cfg["checks"][0]["timeout_s"] = 1800                                   # a definition change, as in the closure
        self.write_config(cfg)
        self.wf("run", "favorites", "unit")
        self.assertIn("definitions", self.wf("stage", "favorites", "AUDIT", expect=1))
        self.wf("stage", "favorites", "FIXING", "--reason", "definitions changed")
        runs = len([e for e in self.state()["checks"]])
        self.wf("stage", "favorites", "TESTING", "--reason", "re-enter testing to recapture the evidence context")
        block = self.block()
        self.assertNotIn("No checks recorded yet", block)
        self.assertIn("| unit |", block)
        self.assertIn("| docs |", block)
        self.assertEqual(runs, len(self.state()["checks"]))                    # no check ran to regenerate the table
        self.assertEqual([], self.table_warnings())


def entry(duration, at, digest="D", **extra):
    base = {"id": "unit", "kind": "result", "status": "passed", "at": at, "duration_s": duration, "command_digest": digest,
            "task": "t0", "supplemental": False}
    base.update(extra)
    return base


class TimeoutAdviceTest(unittest.TestCase):
    """FR-7, EC-17 to EC-19, EC-24, AC-8."""

    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.repo = pathlib.Path(self._dir.name)

    def state(self, slug, entries, raw=None):
        folder = self.repo / ".ai-dev-workflow" / "tasks" / slug
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "state.json").write_text(raw if raw is not None else json.dumps({"checks": entries}), encoding="utf-8")

    def advice(self, timeout=900, digest="D"):
        return checks_core.timeout_advice(self.repo, "unit", digest, timeout)

    def test_a_timeout_below_one_point_two_times_the_longest_comparable_run_is_advised(self):
        self.state("a", [entry(731.3, "2026-12-10T13:27:00Z"), entry(987.6, "2026-12-11T00:14:00Z")])
        advice = self.advice(900)
        self.assertEqual((987.6, 1500, 2), (advice["longest_s"], advice["suggested_s"], advice["samples"]))
        self.assertIn("The configured timeout is unchanged.", advice["text"])
        self.assertIsNone(self.advice(1800))                   # 1800 >= 1.2 * 987.6
        self.assertIsNone(self.advice(1185.2))

    def test_no_history_or_no_comparable_history_gives_no_advice(self):  # EC-17
        self.assertIsNone(self.advice())
        self.state("a", [entry(5000, "2026-12-11T00:00:00Z", digest="other"), entry(5000, "2026-12-11T00:01:00Z", digest=None),
                         entry(5000, "2026-12-11T00:02:00Z", supplemental=True),
                         entry(5000, "2026-12-11T00:03:00Z", shared_execution={"origin": "elsewhere", "run": "r", "tasks": []}),
                         entry("slow", "2026-12-11T00:04:00Z"), entry(-3, "2026-12-11T00:05:00Z"), entry(True, "x")])
        self.assertIsNone(self.advice())                       # EC-24: only comparable full executions count

    def test_a_result_blocked_by_a_timeout_counts_as_at_least_its_timeout(self):  # EC-18
        self.state("a", [entry(900.0, "2026-12-10T23:59:00Z", status="blocked", failure_kind="timeout")])
        self.assertEqual(900.0, self.advice(900)["longest_s"])

    def test_only_the_newest_five_comparable_results_are_compared(self):
        self.state("a", [entry(5000, "2026-01-01T00:00:00Z")] + [entry(100 + i, f"2026-12-0{i + 1}T00:00:00Z") for i in range(5)])
        self.assertIsNone(self.advice(300))                    # the old 5000 s run is outside the newest five

    def test_unreadable_oversized_and_surplus_state_files_are_skipped_and_at_most_twenty_are_read(self):  # EC-24
        self.state("bad", [], raw="{not json")
        self.state("odd", [], raw=json.dumps({"checks": "nope"}))
        for i in range(25):
            self.state(f"t{i:02d}", [entry(10, f"2026-12-{i % 9 + 1:02d}T00:00:00Z")])
        big = self.repo / ".ai-dev-workflow" / "tasks" / "t00" / "state.json"
        with mock.patch.object(checks_core, "ADVICE_BYTES", 10), mock.patch.object(pathlib.Path, "read_text", autospec=True,
                                                                                    side_effect=pathlib.Path.read_text) as read:
            self.assertIsNone(self.advice(5))
            self.assertEqual(0, read.call_count)               # all are over the byte bound: none is read
        with mock.patch.object(pathlib.Path, "read_text", autospec=True, side_effect=pathlib.Path.read_text) as read:
            self.advice(5)
            self.assertLessEqual(read.call_count, checks_core.ADVICE_FILES)
        self.assertTrue(big.exists())


class TimeoutAdviceRunTest(ScopedCase):
    def seed_slow_history(self):
        cfg = self.config()
        digest = scope_core.command_digest(cfg["checks"][0])
        state = json.loads((self.task / "state.json").read_text())
        state["checks"].append(entry(5000, "2026-12-11T00:00:00Z", digest=digest, task="favorites"))
        (self.task / "state.json").write_text(json.dumps(state))

    def test_run_prints_the_advisory_returns_it_and_changes_nothing_else(self):  # EC-19
        self.setup_scoped(declare=False)
        self.seed_slow_history()
        before = (self.repo / ".ai-dev-workflow" / "config.json").read_bytes()
        out = self.wf("run", "favorites", "unit")
        self.assertIn("Advisory: check 'unit' has timeout_s 1800", out)
        self.assertIn("passed", out)
        self.assertEqual(before, (self.repo / ".ai-dev-workflow" / "config.json").read_bytes())
        result = api.run_check(repo=self.repo, task="favorites", check="unit", agent="test-agent")
        self.assertEqual(5000.0, result["timeout_advice"]["longest_s"])
        targeted = [e for e in self.state()["checks"] if e["id"] == "unit"][-1]
        self.assertEqual(scope_core.command_digest(self.config()["checks"][0]), targeted["command_digest"])

    def test_timeout_reason_and_history_use_one_advisory_read(self):
        self.setup_scoped(declare=False)
        self.seed_slow_history()
        with mock.patch.object(api, "timeout_advice", wraps=api.timeout_advice) as advise, mock.patch.object(
                api, "execute", return_value=(None, "", 0.2, "timed out")):
            out = self.wf("run", "favorites", "unit", expect=1)
        self.assertEqual(1, advise.call_count)
        self.assertIn("Comparable recorded runs", out)
        result = self.state()["checks"][-1]
        self.assertEqual(("blocked", 1800, 0.2), (result["status"], result["timeout_s"], result["duration_s"]))

    def test_a_run_without_comparable_history_prints_no_advisory(self):
        self.setup_scoped(declare=False)
        self.assertNotIn("Advisory", self.wf("run", "favorites", "unit"))


class ActualFiguresTest(unittest.TestCase):
    """FR-8: the ACTUAL part of SC-6 comes only from recorded results and never from the synthetic part."""

    def test_full_and_targeted_executions_and_elapsed_time_are_read_from_state(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("measure", pathlib.Path(__file__).resolve().parents[1] / "tools" /
                                                       "measure_evidence_scenarios.py")
        measure = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(measure)
        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp) / ".ai-dev-workflow" / "tasks" / "t"
            folder.mkdir(parents=True)
            checks = [entry(10, "2026-12-11T00:00:00Z", task="t"), entry(20, "2026-12-11T00:10:00Z", task="t"),
                      entry(2, "2026-12-11T00:05:00Z", task="t", supplemental=True),
                      entry(20, "2026-12-11T00:11:00Z", task="t", shared_execution={"origin": "other", "run": "r", "tasks": []})]
            (folder / "state.json").write_text(json.dumps({"checks": checks}), encoding="utf-8")
            figures = measure.actual_figures(pathlib.Path(tmp), ["t", "missing"])
        self.assertEqual((2, 1, [10.0, 20.0], 30.0, 600.0),
                         (figures["t"]["full_executions"], figures["t"]["targeted_executions"], figures["t"]["full_durations_s"],
                          figures["t"]["full_seconds_total"], figures["t"]["elapsed_verification_seconds"]))
        self.assertEqual({"available": False}, figures["missing"])


class SupplementalSharedRunTest(SharedCase):
    """FR-4, EC-13, AC-5: through supported operations only (`run <task> <check> <target>` and `run --also`)."""

    def checks(self):
        marker = str(self.counter()).replace("\\", "/")
        code = f"import sys; open('{marker}', 'a').write('x'); sys.exit(1 if 'fail' in sys.argv[1:] else 0)"
        return [{"id": "unit", "name": "unit", "required": True, "accepts_args": True, "command": f'"{PY}" -c "{code}"'}]

    def test_a_newer_supplemental_failure_during_the_execution_excludes_the_participant(self):
        self.setup_tasks()
        real = api.execute
        done = []

        def during(*a, **k):
            if not done:
                done.append(1)
                self.wf("run", "bravo", "unit", "fail", expect=None)     # a targeted run that fails, recorded in bravo
            return real(*a, **k)
        with mock.patch.object(api, "execute", during):
            result = self.shared()
        self.assertIn("a newer result", self.row(result, "bravo")["reason"])  # mutation-witness
        latest = self.results("bravo")[-1]
        self.assertTrue(latest["supplemental"])
        self.assertEqual("failed", latest["status"])                       # not hidden, not superseded
        self.assertEqual(1, len(self.results("bravo")))
        self.assertNotIn("shared_execution", latest)
        self.assertTrue(self.row(result, "alpha")["recorded"])
        self.assertTrue(self.row(result, "charlie")["recorded"])
        self.assertTrue(result["incomplete"])

    def test_same_second_identical_full_results_cannot_supersede_the_participant(self):
        self.setup_tasks()
        real = api.execute
        fixed = "2026-12-11T00:00:00Z"
        with mock.patch.object(api, "now_iso", return_value=fixed):
            self.wf("run", "bravo", "unit", "--blocked", "fixture unavailable")

            def during(*a, **k):
                self.wf("run", "bravo", "unit", "--blocked", "fixture unavailable")
                return real(*a, **k)

            with mock.patch.object(api, "execute", during):
                result = self.shared()
        self.assertIn("a newer result", self.row(result, "bravo")["reason"])
        entries = self.results("bravo")
        self.assertEqual(2, len(entries))
        self.assertEqual(1, len({(e["at"], e["invocation"], e["status"]) for e in entries}))
        self.assertEqual(entries[0], entries[1])  # even the complete result payload cannot distinguish the writes

    def test_a_supplemental_result_recorded_before_the_run_does_not_exclude_anyone(self):
        self.setup_tasks()
        self.wf("run", "bravo", "unit", "pass")
        result = self.shared()
        self.assertFalse(result["incomplete"])
        self.assertTrue(self.row(result, "bravo")["recorded"])
        self.assertEqual(2, len(self.results("bravo")))


class ReviewFixesPureTest(unittest.TestCase):
    """Independent delta review R-1 (table rows), R-4 (glob time), R-6 (empty value)."""

    TABLE = ("<!-- aidw:checks:start -->\n| Check | Status | Summary | Code fingerprint | When | Agent |\n|---|---|---|---|---|---|\n"
             "{rows}\n<!-- aidw:checks:end -->")

    def problems(self, rows, latest, fresh, judged):
        text = self.TABLE.format(rows="\n".join(rows))
        with mock.patch.object(checks_core, "latest_results", return_value=latest):
            return checks_core.table_problems({}, fresh, text, judged)

    def test_a_pipe_in_a_summary_does_not_shift_the_cells(self):
        latest = {"unit": {"at": "2026-01-01T00:00:00Z", "status": "passed"}}
        row = "| unit | passed | 12 passed \\| 0 failed | `abc` | 2026-01-01T00:00:00Z | codex |"
        self.assertEqual([], self.problems([row], latest, ["unit"], ["unit"]))

    def test_an_optional_or_ad_hoc_row_is_not_reported_as_stale(self):
        latest = {"unit": {"at": "t1", "status": "passed"}, "opt": {"at": "t2", "status": "passed"},
                  "adhoc": {"at": "t3", "status": "passed"}}
        rows = ["| adhoc | passed | x | `a` | t3 | codex |", "| opt | passed | x | `a` | t2 | codex |",
                "| unit | passed | x | `a` | t1 | codex |"]
        self.assertEqual([], self.problems(rows, latest, ["unit"], ["unit"]))

    def test_a_judged_row_that_is_no_longer_fresh_and_a_missing_row_are_still_reported(self):
        latest = {"unit": {"at": "t1", "status": "passed"}}
        stale = self.problems(["| unit | passed | x | `a` | t1 | codex |"], latest, [], ["unit"])
        self.assertTrue(any("no longer fresh for: unit" in p for p in stale))
        missing = self.problems([], latest, ["unit"], ["unit"])
        self.assertTrue(any("lacks the fresh result of: unit" in p for p in missing))

    def test_a_pathological_glob_is_matched_in_linear_time(self):
        import time
        pattern = "*a" * 11 + "*b"
        self.assertTrue(scope_core.safe_pattern(pattern))
        started = time.monotonic()
        self.assertFalse(scope_core.matches(pattern, "a" * 60))
        self.assertTrue(scope_core.matches(pattern, "a" * 60 + "b"))
        self.assertLess(time.monotonic() - started, 1.0)

    def test_glob_semantics_are_unchanged(self):
        for pattern, path, expected in [("lib/**", "lib/a/b.dart", True), ("**/*.md", "x.md", True), ("**/*.md", "d/e/x.md", True),
                                        ("*.md", "d/x.md", False), ("a/**/b", "a/b", True), ("a/**/b", "a/x/y/b", True),
                                        ("a/**/b", "a/xb", False), ("lib/?.dart", "lib/ab.dart", False), ("**", "dir/odd\nname", True)]:
            self.assertEqual(expected, scope_core.matches(pattern, path), (pattern, path))

    def test_only_an_exactly_empty_value_removes_and_commas_or_blanks_are_malformed(self):
        self.assertEqual({"unit": []}, api._split_declaration("--depends-on", ["unit="]))
        for value in ("unit=,", "unit= ", "unit=, ,"):
            with self.assertRaises(api.WorkflowError):
                api._split_declaration("--depends-on", [value])


class ScopedIdentityMemoTest(ScopedCase):
    """R-5: FR-1 asks for each scoped identity once per key inside one evaluation."""

    def test_the_scoped_identity_is_computed_once_per_evaluation_and_afresh_outside_one(self):
        self.setup_scoped()
        self.wf("run", "favorites", "unit")
        root, cfg, state = api._task(self.repo, "favorites")
        with mock.patch.object(scope_core, "scoped_scope", wraps=scope_core.scoped_scope) as spy:
            with ctx.read_only_evaluation():
                first = gates.check_freshness(root, state, cfg)
                gates.check_freshness(root, state, cfg)
                gates.check_freshness(root, state, cfg)
            once = spy.call_count
            spy.reset_mock()
            for _ in range(3):
                gates.check_freshness(root, state, cfg)
            scoped_checks = 2                                    # the fixture declares a scope for `unit` and for `docs`
            self.assertEqual(scoped_checks, once)                # once per check across three evaluations of freshness
            self.assertEqual(3 * scoped_checks, spy.call_count)  # outside an evaluation nothing is shared
        self.assertEqual("fresh", {c["id"]: f for c, _, f in first}["unit"])


class MemoReadSemanticsTest(ScopedCase):
    """R-13: a lock taken inside a memoized read keeps the memo; every other lock ends it."""

    def test_a_lock_taken_while_computing_a_memoized_read_does_not_end_the_memo(self):
        def read_under_a_lock():
            with locked_records(self.repo, ["favorites"]):
                return 1
        with ctx.read_only_evaluation():
            self.assertEqual(1, ctx.memoized("probe", "k", read_under_a_lock))
            self.assertTrue(ctx.active())

    def test_a_lock_outside_a_memoized_read_ends_the_memo(self):
        with ctx.read_only_evaluation():
            with locked_records(self.repo, ["favorites"]):
                self.assertFalse(ctx.active())



class MemoInvalidationTest(unittest.TestCase):
    def test_a_write_inside_a_memoized_read_still_ends_the_memo_and_keeps_no_value(self):
        calls = []
        with ctx.read_only_evaluation():
            def compute():
                calls.append(1)
                ctx.invalidate()
                return 7
            self.assertEqual(7, ctx.memoized("probe", "w", compute))
            self.assertEqual(7, ctx.memoized("probe", "w", compute))
            self.assertEqual(2, len(calls))


if __name__ == "__main__":
    unittest.main()
