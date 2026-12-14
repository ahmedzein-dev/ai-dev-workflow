"""F2.5.3 shared execution: `run <task> <check> --also <tasks>` (FR-11 to FR-13, EC-9 to EC-13, EC-19, EC-23, EC-37,
EC-40, EC-41, AC-11, AC-12). One execution; each task receives its own engine-produced entry or a reason."""
from __future__ import annotations

import json
import threading
import time
from unittest import mock

from helpers import FILLED_PLAN, FILLED_SPEC, PY, WorkflowTestCase
from aidw import api
from aidw.store.lock import locked_records


class SharedCase(WorkflowTestCase):
    def counter(self):
        return self.tmp / "executions.txt"

    def checks(self):
        marker = "../executions.txt"
        return [{"id": "unit", "name": "unit", "required": True,
                 "command": f'"{PY}" -c "open(\'{marker}\', \'a\').write(\'x\')"'}]

    def build(self, slug: str, spec: str = FILLED_SPEC) -> None:
        self.wf("new", slug, "--title", f"Task {slug}", "--invocation", f"/ai-dev-workflow task {slug}")
        self.wf("discover", slug, "--inspected", "app.py", "--summary", "Add favorites to app.py; no sharing.")
        self.wf("stage", slug, "DEPENDENCIES")
        self.write(f".ai-dev-workflow/tasks/{slug}/dependencies.md", "# Dependencies\n\nNo dependencies identified — local.\n")
        self.wf("stage", slug, "SPECIFICATION")
        self.write(f".ai-dev-workflow/tasks/{slug}/spec.md", spec)
        self.wf("review", slug, "--map", "REQ-1=AC-1", "--map", "REQ-2=test:favorites list test",
                "--pass", "J1", "--pass", "J2", "--pass", "J3", "--pass", "J4", "--note", "J3=No new structures; extends app.py.")
        self.wf("stage", slug, "SPEC_APPROVAL")
        self.wf("approve", slug, "spec", "--evidence", "Approve spec v1")
        self.write(f".ai-dev-workflow/tasks/{slug}/plan.md", FILLED_PLAN)
        self.wf("stage", slug, "PLAN_APPROVAL")
        self.wf("approve", slug, "plan", "--evidence", "Plan approved, go ahead")

    def setup_tasks(self, slugs=("alpha", "bravo", "charlie"), specs=None) -> None:
        from helpers import use_seed
        if type(self).checks is SharedCase.checks and specs is None and tuple(slugs) in (("alpha", "bravo"), ("alpha", "bravo", "charlie")):
            use_seed(self, ("shared", tuple(slugs)), lambda: self._build_tasks(slugs, specs))
        else:
            self._build_tasks(slugs, specs)

    def _build_tasks(self, slugs, specs):
        self.init(checks=self.checks())
        for slug in slugs:
            self.build(slug, (specs or {}).get(slug, FILLED_SPEC))
        # Supported operations only: each `new` pauses the previous task, so the last task is active and the rest are
        # paused. Nothing here edits a task's status or the ACTIVE pointer.

    def path(self, slug):
        return self.repo / ".ai-dev-workflow" / "tasks" / slug / "state.json"

    def load(self, slug) -> dict:
        return json.loads(self.path(slug).read_text())

    def set_status(self, slug, status) -> None:
        state = self.load(slug)
        state["status"] = status
        self.path(slug).write_text(json.dumps(state, indent=2))

    def edit_state(self, slug, mutate) -> None:
        state = self.load(slug)
        mutate(state)
        self.path(slug).write_text(json.dumps(state, indent=2))

    def results(self, slug) -> list:
        return [e for e in self.load(slug)["checks"] if e["id"] == "unit"]

    def executions(self) -> int:
        return len(self.counter().read_text()) if self.counter().exists() else 0

    def shared(self, primary="charlie", also=("alpha", "bravo")):
        return api.run_shared(repo=self.repo, task=primary, check="unit", also=list(also), agent="test-agent")

    def row(self, result, slug) -> dict:
        return next(r for r in result["rows"] if r["task"] == slug)


class SharedRunTest(SharedCase):
    def test_one_execution_gives_each_task_its_own_valid_entry(self):  # AC-11
        self.setup_tasks()
        result = self.shared()
        self.assertEqual(1, self.executions())
        self.assertFalse(result["incomplete"])
        entries = {s: self.results(s)[-1] for s in ("alpha", "bravo", "charlie")}
        for slug, entry in entries.items():
            self.assertEqual(slug, entry["task"])
            self.assertEqual(["alpha", "bravo", "charlie"], entry["shared_execution"]["tasks"])
            self.assertEqual(result["run"], entry["shared_execution"]["run"])
        self.assertEqual(1, len({e["output_sha256"] for e in entries.values()}))
        self.assertEqual(1, len({e["at"] for e in entries.values()}))
        for slug in entries:
            state = self.load(slug)
            from aidw.core import gates
            root, cfg = self.repo, api.load_config(self.repo)
            fresh = {c["id"]: f for c, _, f in gates.check_freshness(root, state, cfg)}
            self.assertEqual("fresh", fresh["unit"], slug)

    def test_paused_tasks_receive_evidence_through_supported_operations_and_stay_paused(self):  # amendment 2026-12-10
        self.setup_tasks()
        self.assertEqual(["paused", "paused", "active"], [self.load(s)["status"] for s in ("alpha", "bravo", "charlie")])
        pointer = (self.repo / ".ai-dev-workflow" / "ACTIVE").read_bytes()
        before = {s: self.load(s) for s in ("alpha", "bravo")}
        result = self.shared()
        self.assertFalse(result["incomplete"])
        self.assertEqual(1, self.executions())
        self.assertEqual(pointer, (self.repo / ".ai-dev-workflow" / "ACTIVE").read_bytes())
        for slug in ("alpha", "bravo"):
            after = self.load(slug)
            self.assertEqual("paused", after["status"])
            self.assertEqual(before[slug]["stage"], after["stage"])
            self.assertEqual(before[slug]["approvals"], after["approvals"])
            self.assertEqual(before[slug]["progress"], after["progress"])
            self.assertEqual(len(before[slug]["checks"]) + 1, len(after["checks"]))
            self.assertEqual(slug, after["checks"][-1]["task"])
        # after `resume` the roles swap, still without editing anything by hand
        self.wf("resume", "alpha")
        again = self.shared(primary="alpha", also=("bravo", "charlie"))
        self.assertFalse(again["incomplete"])
        self.assertEqual(["active", "paused", "paused"], [self.load(s)["status"] for s in ("alpha", "bravo", "charlie")])

    def test_closed_tasks_invalid_approvals_and_an_unestablished_active_owner_are_excluded_with_their_reason(self):  # EC-10, EC-23
        self.setup_tasks(("alpha", "bravo", "charlie", "delta", "echo"))   # the ACTIVE pointer names echo
        self.set_status("bravo", "closed")                      # negative cases only: these states are set directly
        self.set_status("charlie", "active")                    # marked active, but the ACTIVE pointer does not name it
        (self.repo / ".ai-dev-workflow/tasks/delta/spec.md").write_text(FILLED_SPEC.replace("newest first", "oldest first"))
        result = self.shared(primary="echo", also=("alpha", "bravo", "charlie", "delta"))
        self.assertEqual(1, self.executions())
        self.assertTrue(self.row(result, "alpha")["recorded"])  # paused and valid: recorded
        self.assertIn("the task is closed", self.row(result, "bravo")["reason"])
        self.assertIn("execution ownership is unestablished", self.row(result, "charlie")["reason"])
        self.assertIn("approval is not valid", self.row(result, "delta")["reason"])
        for slug in ("bravo", "charlie", "delta"):
            self.assertEqual([], self.results(slug))
        self.assertTrue(result["incomplete"])
        self.assertEqual(1, len(self.results("echo")))

    def test_valid_approvals_that_differ_between_tasks_are_recorded_each_on_its_own_context(self):  # EC-9, EC-23
        self.setup_tasks(("alpha", "bravo", "charlie"), specs={"alpha": FILLED_SPEC.replace("newest first", "oldest first")})
        result = self.shared()
        self.assertFalse(result["incomplete"])
        self.assertNotEqual(self.results("alpha")[-1]["invocation"], self.results("charlie")[-1]["invocation"])
        self.assertEqual(self.results("bravo")[-1]["invocation"], self.results("charlie")[-1]["invocation"])

    def test_a_task_not_named_runs_the_check_normally(self):
        self.setup_tasks()
        self.shared(also=("alpha",))
        self.assertEqual([], self.results("bravo"))
        self.wf("run", "bravo", "unit")
        self.assertEqual(2, self.executions())
        self.assertNotIn("shared_execution", self.results("bravo")[-1])

    def test_content_changed_during_the_run_is_found_and_nothing_is_recorded(self):  # EC-19
        self.setup_tasks()
        real = api.execute

        def changing(*a, **k):
            self.write("app.py", "changed during the run\n")
            return real(*a, **k)
        with mock.patch.object(api, "execute", changing):
            with self.assertRaises(api.WorkflowError) as caught:
                self.shared()
        self.assertIn("Verification inputs changed", str(caught.exception))
        self.assertTrue(all(not r["recorded"] for r in caught.exception.shared_rows))
        for slug in ("alpha", "bravo", "charlie"):
            self.assertEqual([], self.results(slug))

    def test_a_newer_independent_result_is_never_superseded_by_the_shared_entry(self):  # EC-40
        self.setup_tasks()
        real = api.execute
        done = []

        def during(*a, **k):
            if not done:
                done.append(1)
                self.wf("run", "bravo", "unit")                 # bravo records its own result meanwhile
            return real(*a, **k)
        with mock.patch.object(api, "execute", during):
            result = self.shared()
        self.assertIn("a newer result", self.row(result, "bravo")["reason"])  # mutation-witness
        self.assertEqual(1, len(self.results("bravo")))
        self.assertNotIn("shared_execution", self.results("bravo")[-1])
        self.assertTrue(self.row(result, "alpha")["recorded"])
        self.assertTrue(result["incomplete"])

    def test_approvals_changed_to_another_valid_pair_exclude_the_participant(self):  # EC-41
        self.setup_tasks()
        real = api.execute
        done = []

        def during(*a, **k):
            if not done:
                done.append(1)
                self.edit_state("bravo", lambda s: s["approvals"]["spec"].update(channel="A1"))
            return real(*a, **k)
        with mock.patch.object(api, "execute", during):
            result = self.shared()
        self.assertIn("approvals changed", self.row(result, "bravo")["reason"])
        self.assertEqual([], self.results("bravo"))
        self.assertTrue(self.row(result, "alpha")["recorded"])

    def test_an_interruption_leaves_the_recorded_entries_valid_and_status_shows_the_run_incomplete(self):  # EC-11, AC-12
        self.setup_tasks()
        real = api._record_shared_entry
        calls = []

        def flaky(*a, **k):
            calls.append(a[1])
            if len(calls) == 2:
                raise KeyboardInterrupt()
            return real(*a, **k)
        with mock.patch.object(api, "_record_shared_entry", flaky):
            with self.assertRaises(KeyboardInterrupt) as caught:
                self.shared()
        rows = {r["task"]: r for r in caught.exception.shared_rows}
        self.assertTrue(rows["charlie"]["recorded"] and rows["alpha"]["recorded"])
        self.assertFalse(rows["bravo"]["recorded"])
        self.assertIn("interrupted", rows["bravo"]["reason"])
        self.assertEqual([], self.results("bravo"))
        self.assertEqual(1, len(self.results("alpha")))
        out = self.wf("status", "charlie")
        self.assertIn("Shared run", out)
        self.assertIn("incomplete", out)
        self.assertIn("bravo", out)

    def test_a_lock_that_is_not_obtained_within_the_budget_is_reported_and_the_others_are_recorded(self):  # EC-12, EC-37
        self.setup_tasks()
        real = api.execute
        release = threading.Event()
        held = threading.Event()

        def holder():
            with locked_records(self.repo, ("bravo",)):
                held.set()
                release.wait(20)

        def during(*a, **k):
            threading.Thread(target=holder, daemon=True).start()
            held.wait(5)
            return real(*a, **k)
        started = time.monotonic()
        try:
            with mock.patch.object(api, "SHARED_DEADLINE_S", 1.5), mock.patch.object(api, "execute", during):
                result = self.shared()
        finally:
            release.set()
        self.assertLess(time.monotonic() - started, 12)
        self.assertIn("Timed out waiting", self.row(result, "bravo")["reason"])
        self.assertTrue(self.row(result, "alpha")["recorded"] and self.row(result, "charlie")["recorded"])
        self.assertEqual([], self.results("bravo"))

    def test_a_copied_entry_is_not_accepted_by_another_task(self):  # FR-7, AC-12
        self.setup_tasks()
        self.shared(also=())
        copied = self.results("charlie")[-1]
        self.edit_state("alpha", lambda s: s["checks"].append(dict(copied)))   # the entry keeps charlie's task id
        from aidw.core import gates
        state = self.load("alpha")
        fresh = {c["id"]: f for c, _, f in gates.check_freshness(self.repo, state, api.load_config(self.repo))}
        self.assertEqual("stale", fresh["unit"])

    def test_an_unconfirmed_command_is_refused_before_anything_runs(self):
        self.setup_tasks()
        with mock.patch.object(api, "_trust_gate", side_effect=api.WorkflowError("not confirmed")):
            with self.assertRaises(api.WorkflowError):
                self.shared()
        self.assertEqual(0, self.executions())


class SharedCliTest(SharedCase):
    def test_the_table_is_printed_and_the_exit_is_non_zero_when_a_task_was_excluded(self):
        self.setup_tasks()
        self.set_status("alpha", "closed")
        out = self.wf("run", "charlie", "unit", "--also", "alpha,bravo", expect=1)
        self.assertIn("Shared run:", out)
        self.assertIn("alpha: NOT recorded — excluded: the task is closed", out)
        self.assertIn("bravo: recorded", out)
        self.assertIn("charlie: recorded", out)
        self.assertIn("incomplete", out)

    def test_all_recorded_exits_zero(self):
        self.setup_tasks()
        out = self.wf("run", "charlie", "unit", "--also", "alpha,bravo")
        self.assertIn("alpha: recorded", out)
        self.assertEqual(1, self.executions())

    def test_incompatible_options_are_refused(self):
        self.setup_tasks()
        for extra in (["--blocked", "no"], ["--baseline"], ["--force"]):
            self.assertIn("cannot be combined", self.wf("run", "charlie", "unit", "--also", "alpha", *extra, expect=1))
        self.assertEqual(0, self.executions())

    def test_unknown_or_builtin_check_is_refused(self):
        self.setup_tasks()
        self.assertIn("configured command check", self.wf("run", "charlie", "nope", "--also", "alpha", expect=1))


if __name__ == "__main__":
    import unittest
    unittest.main()
