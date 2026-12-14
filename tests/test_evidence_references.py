"""Explicit check references in acceptance rows (`check:<id>`), legacy rows and manual evidence."""
from __future__ import annotations

import json
import unittest

from helpers import FILLED_PLAN, FILLED_SPEC, PY, WorkflowTestCase
from aidw.core.gates import check_references, reference_problems

ROWS = "| AC-1 | Passed | {a} |\n| EC-1 | Passed | {b} |\n| DW-1 | Passed | {c} |\n| DW-2 | Passed | {d} |\n"
GOOD = "unit check, check:unit"
MANUAL = "Opened the app on the iPhone and tapped the heart; the owner confirmed it"
CHECKS = [{"id": "unit", "name": "unit check", "command": f'"{PY}" -c "pass"', "required": True,
           "accepts_args": True},
          {"id": "lint", "name": "lint", "command": f'"{PY}" -c "pass"', "required": False}]


class ReferenceTokenTest(unittest.TestCase):
    def test_only_the_explicit_token_is_a_reference(self) -> None:
        self.assertEqual((["unit"], 0), check_references("check:unit"))
        self.assertEqual((["unit", "lint"], 0), check_references("see check:unit and `check:lint`."))
        self.assertEqual(([], 0), check_references("`unit` check passed"))
        self.assertEqual(([], 0), check_references("xcheck:unit"))

    def test_malformed_tokens_are_counted(self) -> None:
        for text in ("check:", "check: unit", "check:-x", "check:.x"):
            self.assertEqual(1, check_references(text)[1], text)

    def test_a_closed_task_is_never_reevaluated(self) -> None:
        rows = {"AC-1": {"status": "Passed", "evidence": "check:ghost"}}
        self.assertEqual(([], [], []), reference_problems(None, {"status": "closed"}, {}, rows))  # type: ignore[arg-type]


class ReferenceGateTest(WorkflowTestCase):
    def to_testing(self, run_unit: bool = True, checks: list | None = None) -> None:
        from helpers import use_seed
        if checks is None:
            use_seed(self, ("references", run_unit), lambda: self._setup_evidence(run_unit, checks))
        else:
            self._setup_evidence(run_unit, checks)

    def _setup_evidence(self, run_unit, checks):
        self.init(checks=checks or CHECKS)
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.wf("approve", "favorites", "spec", "--evidence", "Approve spec v1")
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN)
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        self.wf("approve", "favorites", "plan", "--evidence", "Plan approved, go ahead")
        self.wf("preflight", "favorites")
        self.write("app.py", "FAVORITES = set()\nprint('hello')\n")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        if run_unit:
            self.wf("run", "favorites", "unit")

    def matrix(self, a: str = GOOD, b: str = GOOD, c: str = GOOD, d: str = GOOD) -> None:
        text = (self.task / "verification.md").read_text(encoding="utf-8")
        text = text.replace("|------|--------|----------|\n", "|------|--------|----------|\n" + ROWS.format(a=a, b=b, c=c, d=d))
        self.write(".ai-dev-workflow/tasks/favorites/verification.md", text)

    def outcome(self) -> dict:
        return json.loads(self.wf("outcome", "favorites", "--json"))

    def refused(self, fragment: str) -> None:
        self.assertIn(fragment, self.wf("stage", "favorites", "AUDIT", expect=1))
        self.assertEqual("Partially Completed", self.outcome()["max"])
        self.assertIn(fragment, " ".join(self.outcome()["reasons"]))

    def test_a_current_required_reference_is_accepted_and_listed_as_validated(self) -> None:
        self.to_testing()
        self.matrix()
        self.wf("stage", "favorites", "AUDIT")

    def test_unknown_check_is_refused(self) -> None:
        self.to_testing()
        self.matrix(a="check:ghost")
        self.refused("check:ghost is not a configured check")

    def test_optional_check_cannot_establish_a_mandatory_criterion(self) -> None:
        self.to_testing()
        self.wf("run", "favorites", "lint")
        self.matrix(a="check:lint")
        self.refused("check:lint is optional")

    def test_missing_and_supplemental_only_evidence_is_refused(self) -> None:
        self.to_testing(run_unit=False)
        self.matrix()
        self.refused("check:unit is missing")
        self.wf("run", "favorites", "unit", "--", "subset")  # a run with arguments is supplemental
        self.refused("check:unit is missing")

    def test_stale_evidence_is_refused(self) -> None:
        self.to_testing()
        self.matrix()
        self.write("app.py", "FAVORITES = set()\nprint('changed')\n")
        self.refused("check:unit is stale")

    def test_blocked_result_is_refused(self) -> None:
        self.to_testing(run_unit=False)
        self.wf("run", "favorites", "unit", "--blocked", "no device available")
        self.matrix()
        self.refused("check:unit has status blocked")

    def test_malformed_references_are_refused(self) -> None:
        self.to_testing()
        for bad in ("check: unit", "check:-x", "check:"):
            self.matrix(a=bad)
            self.refused("must be check:<id>")
            self.write(".ai-dev-workflow/tasks/favorites/verification.md",
                       (self.task / "verification.md").read_text(encoding="utf-8").replace(ROWS.format(a=bad, b=GOOD, c=GOOD, d=GOOD), ""))

    def test_legacy_and_manual_rows_stay_accepted_but_are_labelled_unvalidated(self) -> None:
        self.to_testing()
        self.matrix(a="unit check `unit`", b=MANUAL, c="inspection of app.py", d="check `unit` passed")
        self.wf("stage", "favorites", "AUDIT")
        outcome = self.outcome()
        notes = " ".join(outcome["notes"])
        self.assertIn("4 Passed rows cite no check:<id> reference", notes)
        self.assertIn("did not validate", notes)
        self.assertNotIn("check:<id>", " ".join(outcome["reasons"]))

    def test_non_passed_rows_are_not_validated(self) -> None:
        self.to_testing()
        text = (self.task / "verification.md").read_text(encoding="utf-8")
        rows = "| AC-1 | Not Verified | check:ghost was not run on a device |\n| EC-1 | Passed | check:unit |\n" \
               "| DW-1 | Passed | check:unit |\n| DW-2 | Passed | check:unit |\n"
        self.write(".ai-dev-workflow/tasks/favorites/verification.md",
                   text.replace("|------|--------|----------|\n", "|------|--------|----------|\n" + rows))
        self.assertNotIn("not a configured check", self.wf("stage", "favorites", "AUDIT", expect=None))


if __name__ == "__main__":
    unittest.main()
