"""F2.5.3 delta-review traceability (FR-17, EC-31, EC-38, AC-15)."""
from __future__ import annotations

from helpers import FILLED_AUDIT
from test_evidence_contexts import ContextCase
from aidw.infra.gitutil import code_fingerprint

ROWS = ["| AC-1 | Passed | check:unit |", "| EC-1 | Passed | check:unit |",
        "| DW-1 | Passed | check:unit passed |", "| DW-2 | Passed | check:privacy |"]


class DeltaCase(ContextCase):
    def audit_text(self, delta=None, reviewer="test-agent", independence="second pass", findings="No findings."):
        text = FILLED_AUDIT.format(findings=findings).replace("**Reviewer:** test-agent", f"**Reviewer:** {reviewer}")
        text = text.replace("**Review independence:** second pass", f"**Review independence:** {independence}")
        if delta is not None:
            text = text.replace("## Dimensions", f"**Delta review of:** {delta[0]}\n**Reviewed changes:** {delta[1]}\n\n## Dimensions", 1)
        return text

    def write_audit(self, **kw):
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", self.audit_text(**kw))

    def first_audit(self):
        self.to_testing(ROWS)
        self.wf("stage", "favorites", "AUDIT")
        self.write_audit()
        self.wf("stage", "favorites", "FINAL_REPORT")
        return self.state()["audit_history"][-1]

    def second_round(self):
        self.wf("stage", "favorites", "FIXING", "--reason", "follow-up fix")
        self.change_code("print('fixed')\n")
        self.wf("stage", "favorites", "TESTING", "--reason", "retest")
        self.rerun()
        self.wf("stage", "favorites", "AUDIT")

    def now(self) -> str:
        return code_fingerprint(self.repo)


class DeltaReviewTest(DeltaCase):
    def test_the_accepted_audit_is_recorded_in_the_tasks_own_history(self):
        entry = self.first_audit()
        self.assertEqual(64, len(entry["sha256"]))
        self.assertEqual(code_fingerprint(self.repo), entry["code"])
        self.assertIn(entry["sha256"][:16], self.wf("status", "favorites"))

    def test_a_correct_delta_review_is_accepted(self):  # AC-15
        entry = self.first_audit()
        self.second_round()
        self.write_audit(delta=(entry["sha256"][:12], f"{entry['code'][:10]}..{self.now()[:10]}"),
                         reviewer="second-reviewer", independence="subagent")
        self.wf("stage", "favorites", "FINAL_REPORT")
        self.assertEqual(2, len(self.state()["audit_history"]))

    def test_each_failing_item_is_refused_by_name(self):  # EC-31
        entry = self.first_audit()
        self.second_round()
        good = (entry["sha256"][:12], f"{entry['code'][:10]}..{self.now()[:10]}")
        cases = {
            "names no audit": (("", good[1]), "second-reviewer", "subagent", "names no audit"),
            "hash that matches nothing": (("0" * 12, good[1]), "second-reviewer", "subagent", "does not match exactly one audit"),
            "too short a hash": ((entry["sha256"][:6], good[1]), "second-reviewer", "subagent", "does not match exactly one audit"),
            "changes identity differs": ((good[0], f"{entry['code'][:10]}..{'0' * 10}"), "second-reviewer", "subagent",
                                         "reviewed-changes identity differs"),
            "scoped identity": ((good[0], "lib/**"), "second-reviewer", "subagent", "reviewed-changes identity differs"),
            "reversed range": ((good[0], f"{self.now()[:10]}..{entry['code'][:10]}"), "second-reviewer", "subagent",
                               "reviewed-changes identity differs"),
            "reviewer is the author": (good, "test-agent", "subagent", "not independent of the author"),
            "reviewer names the author": (good, "test-agent (subagent)", "subagent", "not independent of the author"),
            "second pass": (good, "second-reviewer", "second pass", "not independent of the author"),
        }
        for label, (delta, reviewer, independence, needle) in cases.items():
            with self.subTest(label):
                self.write_audit(delta=delta, reviewer=reviewer, independence=independence)
                out = self.wf("stage", "favorites", "FINAL_REPORT", expect=1)  # mutation-witness
                self.assertIn(needle, out)
                self.assertIn("Delta review:", out)
        self.assertEqual(1, len(self.state()["audit_history"]))

    def test_a_task_without_a_recorded_audit_has_nothing_to_name(self):
        self.to_testing(ROWS)
        self.wf("stage", "favorites", "AUDIT")
        self.write_audit(delta=("a" * 12, "a" * 10 + ".." + self.now()[:10]), reviewer="second-reviewer", independence="subagent")
        self.assertIn("no recorded audit", self.wf("stage", "favorites", "FINAL_REPORT", expect=1))

    def test_a_delta_review_never_lowers_the_audit_requirement(self):
        entry = self.first_audit()
        self.second_round()
        header = "| ID | Severity | Dimension | Finding | Location | Disposition | Notes |\n|---|---|---|---|---|---|---|\n"
        self.write_audit(delta=(entry["sha256"][:12], f"{entry['code'][:10]}..{self.now()[:10]}"), reviewer="second-reviewer",
                         independence="subagent", findings=header + "| F-1 | Important | C | Duplicated logic | app.py | Open | |\n")
        self.assertIn("still Open", self.wf("stage", "favorites", "FINAL_REPORT", expect=1))
        self.assertEqual("Partially Completed", __import__("json").loads(self.wf("outcome", "favorites", "--json"))["max"])

    def test_an_ordinary_audit_is_unchanged_by_the_traceability_lines(self):
        self.first_audit()
        self.assertEqual("FINAL_REPORT", self.state()["stage"])

    def test_a_change_outside_every_scope_after_the_delta_review_makes_the_audit_not_current(self):  # EC-38
        entry = self.first_audit()
        self.second_round()
        self.write_audit(delta=(entry["sha256"][:12], f"{entry['code'][:10]}..{self.now()[:10]}"),
                         reviewer="second-reviewer", independence="subagent")
        self.write("README.md", "outside every declaration\n")       # the whole-repository identity moves on
        out = self.wf("stage", "favorites", "FINAL_REPORT", expect=1)
        self.assertIn("Audit evidence changed since review started: code", out)
        self.assertIn("reviewed-changes identity differs", out)


if __name__ == "__main__":
    import unittest
    unittest.main()
