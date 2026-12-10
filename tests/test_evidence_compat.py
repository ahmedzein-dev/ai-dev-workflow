"""F2.5.3 compatibility: state written by an older engine is read as before; every new field is additive (FR-20)."""
from __future__ import annotations

import json

from test_scoped_freshness import ScopedCase

NEW_TOP = ("metrics", "audit_history", "carry_over", "matrix_components", "matrix_capture", "audit_components",
           "audit_capture", "report_components")
NEW_ENTRY = ("scope", "task", "shared_execution")


class OlderStateTest(ScopedCase):
    def strip(self) -> None:
        path = self.task / "state.json"
        state = json.loads(path.read_text())
        for key in NEW_TOP:
            state.pop(key, None)
        for entry in state["checks"]:
            for key in NEW_ENTRY:
                entry.pop(key, None)
        for mark in state["progress"].values():
            mark.pop("evidence_semantics", None)
        path.write_text(json.dumps(state, indent=2))

    def test_status_outcome_and_check_read_an_older_state_and_show_no_invented_counts(self):
        self.setup_scoped(declare=False)
        self.strip()
        out = self.wf("status", "favorites")
        self.assertIn("Retained results consumed: 0", out)
        self.assertIn("Unavailable metrics: counts before this engine kept them", out)
        self.wf("outcome", "favorites", expect=None)
        self.wf("check", "favorites", expect=None)

    def test_results_without_a_scope_field_keep_todays_whole_repository_verdicts(self):
        self.setup_scoped(declare=False)
        self.strip()
        self.assertEqual({"unit": "fresh", "docs": "fresh"}, self.freshness())
        self.write("README.md", "x\n")
        self.assertEqual({"unit": "stale", "docs": "stale"}, self.freshness())

    def test_an_older_context_with_a_changed_tree_names_the_older_engine_and_one_cycle(self):
        self.setup_scoped(declare=False)
        self.strip()
        self.wf("stage", "favorites", "AUDIT") if False else None
        self.write("lib/a.dart", "changed after the older context\n")
        self.wf("run", "favorites", "unit")
        self.wf("run", "favorites", "docs")
        out = self.wf("stage", "favorites", "AUDIT", expect=1)
        self.assertIn("recorded by an older engine", out)
        self.assertIn("FIXING and re-enter TESTING once", out)
        self.wf("stage", "favorites", "FIXING", "--reason", "record components")
        self.wf("stage", "favorites", "TESTING", "--reason", "retest")
        self.assertEqual({"binding", "definitions", "code"}, set(self.state()["matrix_components"]))

    def test_an_older_context_with_nothing_changed_is_still_equal_as_a_whole(self):
        self.setup_scoped(declare=False)
        self.strip()
        self.wf("stage", "favorites", "AUDIT")


if __name__ == "__main__":
    import unittest
    unittest.main()
