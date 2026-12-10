"""F2.5.3 counters: five separately labelled values, written only by mutating operations (FR-18, EC-25, AC-16)."""
from __future__ import annotations

import json

from helpers import PY
from test_scoped_freshness import ScopedCase, CHECKS, WORDS
from test_shared_run import SharedCase
from aidw import api


class CounterTest(ScopedCase):
    def state_bytes(self) -> bytes:
        return (self.task / "state.json").read_bytes()

    def test_read_only_commands_leave_state_bytes_unchanged_and_show_the_same_values(self):  # EC-25
        self.setup_scoped()
        self.wf("stage", "favorites", "AUDIT")
        before = self.state_bytes()
        first = self.wf("status", "favorites")
        for _ in range(3):
            self.wf("status", "favorites")
            self.wf("outcome", "favorites")
        self.assertEqual(before, self.state_bytes())
        self.assertEqual(first, self.wf("status", "favorites"))

    def test_the_five_values_are_labelled_and_an_estimate_is_called_one(self):
        self.setup_scoped()
        self.wf("stage", "favorites", "AUDIT")
        out = self.wf("status", "favorites")
        for label in ("Retained results consumed:", "Eliminated executions (actual):", "Estimated duration saved (an estimate",
                      "Measured execution time of runs that executed", "Unavailable metrics:"):
            self.assertIn(label, out)
        self.assertIn("not a saving", out)

    def test_ordinary_consumption_of_a_fresh_result_is_not_an_elimination(self):
        self.setup_scoped(declare=False)
        self.wf("stage", "favorites", "AUDIT")
        metrics = self.state()["metrics"]
        self.assertEqual(2, len(metrics["consumed"]))
        self.assertEqual({}, metrics["eliminated"])

    def test_a_scoped_result_consumed_while_the_whole_fingerprint_differs_is_one_elimination_written_once(self):
        self.setup_scoped()
        self.write("README.md", "outside every declaration\n")               # whole fingerprint moves, scoped results stay fresh
        self.assertEqual({"unit": "fresh", "docs": "fresh"}, self.freshness())
        self.rows_confirmed()
        self.wf("stage", "favorites", "AUDIT")
        eliminated = self.state()["metrics"]["eliminated"]
        self.assertEqual({"unit", "docs"}, {v["check"] for v in eliminated.values()})
        self.assertTrue(all(isinstance(v["duration_s"], float) for v in eliminated.values()))
        self.wf("stage", "favorites", "FINAL_REPORT", expect=None)            # a second consuming operation: its own keys
        keys = set(self.state()["metrics"]["eliminated"])
        self.assertEqual(2, sum(1 for k in keys if k.startswith("AUDIT:")))   # not written twice for AUDIT
        self.wf("status", "favorites")
        self.assertEqual(keys, set(self.state()["metrics"]["eliminated"]))

    def rows_confirmed(self):
        token = f"confirmed-at:{self.fp10()}"
        for item, text in (("DW-1", "check:unit; check:docs"),):
            pass


class SharedCounterTest(SharedCase):
    def test_participants_that_did_not_execute_are_the_eliminations_and_the_executing_task_is_not(self):
        self.setup_tasks()
        result = self.shared()
        self.assertEqual({}, self.load("charlie").get("metrics", {}).get("eliminated", {}))
        for slug in ("alpha", "bravo"):
            eliminated = self.load(slug)["metrics"]["eliminated"]
            self.assertEqual(1, len(eliminated))
            self.assertIn(result["run"], next(iter(eliminated)))
        out = self.wf("status", "alpha")
        self.assertIn("Eliminated executions (actual): 1", out)
        self.assertIn("Measured execution time of runs that executed in this task: 0.0 s over 0 run(s)", out)
        self.assertIn("Measured execution time of runs that executed in this task:", self.wf("status", "charlie"))

    def test_an_excluded_participant_has_no_elimination(self):
        self.setup_tasks()
        self.set_status("alpha", "paused")
        self.shared()
        self.assertNotIn("metrics", self.load("alpha"))


if __name__ == "__main__":
    import unittest
    unittest.main()
