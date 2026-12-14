"""Verification evidence (freshness, analyzer baselines) and the final-status caps."""
from __future__ import annotations

import json
import unittest
from unittest import mock

from helpers import FILLED_AUDIT, FILLED_PLAN, FILLED_REPORT, FILLED_SPEC, MATRIX_ROWS, PY, WorkflowTestCase, git
from aidw import api
from aidw.core import evidence
from aidw.errors import WorkflowError
from workflow import decode_command_output, parse_analyzer

FINDINGS_HEADER = ("| ID | Severity | Dimension | Finding | Location | Disposition | Notes |\n"
                   "|----|----------|-----------|---------|----------|-------------|-------|\n")


class AnalyzerParsingTest(unittest.TestCase):
    def test_analyzer_accepts_windows_replacement_separators(self) -> None:
        issues, counts = parse_analyzer("   info ? Style hint ? lib/a.dart:3:3 ? style\n")
        self.assertEqual(counts, {"error": 0, "warning": 0, "info": 1})
        self.assertEqual(issues[0]["code"], "style")

    def test_analyzer_decodes_windows_code_page_output(self) -> None:
        output = "   info • Style hint • lib/a.dart:3:3 • style\n"
        with mock.patch("workflow.locale.getpreferredencoding", return_value="cp1252"):
            decoded = decode_command_output(output.encode("cp1252"))
        issues, counts = parse_analyzer(decoded)
        self.assertEqual(counts, {"error": 0, "warning": 0, "info": 1})
        self.assertEqual(issues[0]["code"], "style")


class EvidenceTest(WorkflowTestCase):
    def test_evidence_goes_stale_when_code_changes_but_not_when_it_is_committed(self) -> None:
        self.to_implementation()
        self.implement_and_test(stage_app=True)
        git(self.repo, "commit", "-q", "-m", "favorites")
        self.wf("stage", "favorites", "AUDIT")
        self.write("app.py", "FAVORITES = set()\nprint('changed after testing')\n")
        self.assertIn("ran on older code", self.wf("outcome", "favorites"))

    def test_a_failed_required_check_blocks_the_audit(self) -> None:
        self.init(checks=[{"id": "unit", "command": f'"{PY}" -c "import sys; sys.exit(3)"', "required": True}])
        self._advance_to_testing()
        self.wf("run", "favorites", "unit", expect=1)
        self.assertIn("failed; move to FIXING", self.wf("stage", "favorites", "AUDIT", expect=1))

    def test_blocked_and_not_applicable_checks(self) -> None:
        self.init(checks=[
            {"id": "unit", "command": f'"{PY}" -c "print(1)"', "required": True},
            {"id": "device", "command": "device-test", "required": True},
            {"id": "codegen", "command": "codegen", "required": True, "when": "models change"}])
        self._advance_to_testing()
        self.assertIn("always required", self.wf("run", "favorites", "device", "--not-applicable", "x", expect=1))
        self.wf("run", "favorites", "device", "--blocked", "no physical device here")
        self.wf("run", "favorites", "codegen", "--not-applicable", "no models changed")
        self.wf("run", "favorites", "unit")
        out = json.loads(self.wf("outcome", "favorites", "--json"))
        self.assertIn("could not run: no physical device here", " ".join(out["reasons"]))

    def test_missing_command_is_refused_before_any_record(self) -> None:
        self.init(checks=[{"id": "unit", "command": "definitely-not-a-real-command-xyz", "required": True}])
        self._advance_to_testing()
        self.assertIn("nothing to confirm", self.wf("run", "favorites", "unit", expect=1))  # F2.6.2: refused before any record

    def test_analyzer_counts_by_severity_and_separates_preexisting_issues(self) -> None:
        self.write("analyzer.py", "import sys\ntext = open('issues.txt').read()\nn = len([x for x in text.splitlines() if x.strip()])\nprint(text)\nprint(f'{n} issues found.' if n else 'No issues found!')\nsys.exit(1 if n else 0)\n")
        self.write("issues.txt", "warning • Old problem • lib/a.dart:1:1 • old_code\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "analyzer fixture")
        self.init(checks=[{"id": "analyze", "command": f'"{PY}" analyzer.py', "parser": "dart-analyzer",
                           "fail_on": ["error", "warning", "new"], "required": True}])
        self._advance_to_implementation()
        self.wf("run", "favorites", "analyze", "--baseline")
        self.write("issues.txt", "warning • Old problem • lib/a.dart:1:1 • old_code\n"
                                 "warning • New problem • lib/b.dart:2:2 • new_code\n")
        self.assertIn("failed", self.wf("run", "favorites", "analyze", expect=1))
        self.write("issues.txt", "warning • Old problem • lib/a.dart:1:1 • old_code\n")
        self.assertIn("preexisting", self.wf("run", "favorites", "analyze"))
        self.write("issues.txt", "   info • Style hint • lib/a.dart:3:3 • style\n"
                                 "warning • Old problem • lib/a.dart:1:1 • old_code\n")
        self.assertIn("failed", self.wf("run", "favorites", "analyze", expect=1))

    def test_infos_alone_do_not_fail_when_only_errors_and_warnings_count(self) -> None:
        self.write("analyzer.py", "import sys\nprint('   info • Style hint • lib/a.dart:3:3 • style')\nprint('1 issue found.')\nsys.exit(1)\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "fixture")
        self.init(checks=[{"id": "analyze", "command": f'"{PY}" analyzer.py', "parser": "dart-analyzer",
                           "fail_on": ["error", "warning"], "required": True}])
        self._advance_to_testing()
        self.assertIn("passed", self.wf("run", "favorites", "analyze"))

    def test_baseline_refused_after_code_changed(self) -> None:
        self.init(checks=[{"id": "analyze", "command": f'"{PY}" -c "print(1)"', "parser": "dart-analyzer", "required": True}])
        self._advance_to_implementation()
        self.write("app.py", "changed\n")
        self.assertIn("would hide new", self.wf("run", "favorites", "analyze", "--baseline", expect=1))

    def test_crashed_analyzer_is_not_stored_and_a_replaced_baseline_is_not_trusted(self):
        self.init(checks=[{"id": "analyze", "command": f'"{PY}" -c "print(1)"', "parser": "dart-analyzer",
                           "required": True}])
        self._advance_to_implementation()
        with mock.patch.object(api, "execute", return_value=(66, "Error: fetch packages first", 0, None)):
            self.assertIn("no baseline was recorded", self.wf("run", "favorites", "analyze", "--baseline", expect=1))
        self.assertNotIn("analyzer", self.state()["baseline"])
        old = "warning \u2022 Old problem \u2022 lib/a.dart:1:1 \u2022 old_code\n1 issue found."
        with mock.patch.object(api, "execute", return_value=(1, old, 0, None)):
            self.wf("run", "favorites", "analyze", "--baseline")
            self.assertIn("preexisting", self.wf("run", "favorites", "analyze"))
            state = self.state()
            state["history"].append(next(e for e in state["history"] if e.get("status") == "baseline"))
            (self.task / "state.json").write_text(json.dumps(state))
            self.assertIn("not trusted", self.wf("run", "favorites", "analyze", expect=1))

    def test_new_only_policy_without_a_trusted_baseline_does_not_pass(self) -> None:
        self.init(checks=[{"id": "analyze", "command": f'"{PY}" -c "print(1)"', "parser": "dart-analyzer",
                           "fail_on": ["new"], "required": True}])
        self._advance_to_implementation()
        old = "warning \u2022 Old problem \u2022 lib/a.dart:1:1 \u2022 old_code\n1 issue found."
        with mock.patch.object(api, "execute", return_value=(1, old, 0, None)):
            self.assertIn("no baseline captured", self.wf("run", "favorites", "analyze", expect=1))
        self.write("app.py", "FAVORITES = set()\n")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        with mock.patch.object(api, "execute", return_value=(1, old, 0, None)):
            self.wf("run", "favorites", "analyze", expect=1)
        self.assertIn("'analyze' failed", self.wf("stage", "favorites", "AUDIT", expect=1))
        self.assertEqual("Partially Completed", json.loads(self.wf("outcome", "favorites", "--json"))["max"])
        self.wf("stage", "favorites", "FIXING", "--reason", "Capture a comparison")
        self.write("app.py", "print('hello')\n")
        with mock.patch.object(api, "execute", return_value=(0, "No issues found!", 0, None)):
            self.assertIn("passed", self.wf("run", "favorites", "analyze"))  # nothing to compare
        with mock.patch.object(api, "execute", return_value=(1, old, 0, None)):
            self.wf("run", "favorites", "analyze", "--baseline")
            self.assertIn("0 new since baseline", self.wf("run", "favorites", "analyze"))
            kept = self.state()["baseline"]["analyzer"]
            state = self.state()
            state["history"].append(next(e for e in state["history"] if e.get("status") == "baseline"))
            (self.task / "state.json").write_text(json.dumps(state))
            self.assertIn("replaced", self.wf("run", "favorites", "analyze", expect=1))
            self.assertEqual(kept, self.state()["baseline"]["analyzer"])

    def test_output_is_redacted_before_it_is_stored(self) -> None:
        self.write("leak.py", "print('api_key=' + 'abcdef0123456789xyz')\n")
        git(self.repo, "add", "leak.py")
        git(self.repo, "commit", "-q", "-m", "fixture")
        self.init(checks=[{"id": "unit", "required": True, "command": f'"{PY}" leak.py'}])
        self._advance_to_testing()
        self.wf("run", "favorites", "unit")
        summary = self.state()["checks"][-1]["summary"]
        self.assertIn("[REDACTED]", summary)
        self.assertNotIn("abcdef0123456789xyz", (self.task / "state.json").read_text(encoding="utf-8"))

    def _advance_to_implementation(self) -> None:
        from helpers import FILLED_PLAN, FILLED_SPEC
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.wf("approve", "favorites", "spec", "--evidence", "approve the spec")
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN)
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        self.wf("approve", "favorites", "plan", "--evidence", "approve the plan")

    def _advance_to_testing(self) -> None:
        self._advance_to_implementation()
        self.wf("preflight", "favorites")
        self.write("app.py", "FAVORITES = set()\n")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")


class OutcomeTest(WorkflowTestCase):
    def setUp(self) -> None:
        super().setUp()
        from helpers import use_seed
        use_seed(self, "outcome-audit", self._build)

    def _build(self):
        self.to_implementation()
        self.implement_and_test()
        self.wf("stage", "favorites", "AUDIT")

    def audit(self, rows: str) -> None:
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings=FINDINGS_HEADER + rows))

    def report(self, status: str) -> None:
        self.write(".ai-dev-workflow/tasks/favorites/report.md", FILLED_REPORT.format(status=status))

    def outcome(self) -> dict:
        return json.loads(self.wf("outcome", "favorites", "--json"))

    def test_open_findings_block_the_final_report(self) -> None:
        self.audit("| F-1 | Minor | C | Naming | app.py | Open | |\n")
        self.assertIn("still Open", self.wf("stage", "favorites", "FINAL_REPORT", expect=1))

    def test_only_minor_findings_can_be_deferred(self) -> None:
        self.audit("| F-1 | Important | B | Layer leak | app.py | Deferred | later |\n")
        self.assertIn("only Minor", self.wf("stage", "favorites", "FINAL_REPORT", expect=1))

    def test_accepted_findings_need_the_users_words(self) -> None:
        self.audit("| F-1 | Important | B | Layer leak | app.py | Accepted | |\n")
        self.assertIn("user's words", self.wf("stage", "favorites", "FINAL_REPORT", expect=1))

    def test_accepted_critical_finding_never_yields_completed(self) -> None:
        self.audit('| F-1 | Critical | D | Token logged | app.py | Accepted | "ship it, we fix it next sprint" |\n')
        self.wf("stage", "favorites", "FINAL_REPORT")
        result = self.outcome()
        self.assertEqual(result["max"], "Partially Completed")
        self.report("Completed")
        self.assertIn("allows at most 'Partially Completed'", self.wf("close", "favorites", expect=1))
        self.report("Completed with Limitations")
        self.wf("close", "favorites", expect=1)
        self.report("Partially Completed")
        self.wf("close", "favorites")

    def test_accepted_important_finding_caps_at_limitations(self) -> None:
        self.audit('| F-1 | Important | C | Duplicate helper | app.py | Accepted | "fine for now" |\n')
        self.wf("stage", "favorites", "FINAL_REPORT")
        self.assertEqual(self.outcome()["max"], "Completed with Limitations")
        self.report("Completed")
        self.wf("close", "favorites", expect=1)
        self.report("Completed with Limitations")
        self.wf("close", "favorites")

    def test_fixed_findings_and_minor_deferrals_allow_completed(self) -> None:
        self.audit("| F-1 | Critical | D | Token logged | app.py | Fixed | re-ran unit |\n"
                   "| F-2 | Minor | C | Naming | app.py | Deferred | cosmetic |\n")
        self.wf("stage", "favorites", "FINAL_REPORT")
        self.assertEqual(self.outcome()["max"], "Completed")

    def test_unverified_items_cap_at_limitations(self) -> None:
        path = self.task / "verification.md"
        path.write_text(path.read_text(encoding="utf-8").replace(
            "| EC-1 | Passed | unit check `unit` |", "| EC-1 | Not Verified | needs a real network drop; no device |"),
            encoding="utf-8")
        self.assertIn("Audit evidence changed", self.wf("stage", "favorites", "FINAL_REPORT", expect=1))
        self.wf("stage", "favorites", "TESTING", "--reason", "Review the updated acceptance matrix")
        self.wf("stage", "favorites", "AUDIT")
        self.audit("")
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
        self.wf("stage", "favorites", "FINAL_REPORT")
        result = self.outcome()
        self.assertEqual(result["max"], "Completed with Limitations")
        self.assertIn("EC-1 is Not Verified", " ".join(result["reasons"]))

    def test_open_blocking_dependency_allows_blocked(self) -> None:
        self.write(".ai-dev-workflow/tasks/favorites/dependencies.md",
                   "| ID | Type | Class | Gate | Owner | Summary |\n|---|---|---|---|---|---|\n"
                   "| DEP-1 | environment | Blocking | completion | DevOps | Production feature flag |\n")
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
        self.wf("stage", "favorites", "FINAL_REPORT")
        result = self.outcome()
        self.assertTrue(result["blocked"])
        self.assertIn("Blocked", result["allowed"])
        self.assertNotIn("Completed", result["allowed"])


class RevisionEvidenceTest(WorkflowTestCase):
    def to_implementation(self):
        from helpers import use_seed
        use_seed(self, "revision-implementation", super().to_implementation)

    def change_spec(self, spec):
        self.wf("stage", "favorites", "SPECIFICATION", "--reason", "Owner revises whole-request behavior")
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", spec)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.wf("approve", "favorites", "spec", "--evidence", "Fixture owner approved the exact revised spec.")

    def review_plan(self, plan, interactive=False):
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", plan)
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        if interactive:
            review = api._review_context(self.repo, "favorites", "plan")
            api._confirm_review(repo=self.repo, task="favorites", agent="test-agent", review=review)
        else:
            self.wf("approve", "favorites", "plan", "--evidence", "Fixture owner approved the exact revised plan.")

    def test_a_b_a_does_not_restore_old_progress_matrix_checks_or_report(self):
        self.to_implementation()
        original = self.state()["baseline"]["implementation"]
        self.implement_and_test(stage_app=True)
        git(self.repo, "commit", "-qm", "Original implementation")
        self.wf("stage", "favorites", "AUDIT")
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
        self.wf("stage", "favorites", "FINAL_REPORT")
        self.write(".ai-dev-workflow/tasks/favorites/report.md", FILLED_REPORT.format(status="Completed"))
        self.change_spec(FILLED_SPEC.replace("appears first", "appears last"))
        self.change_spec(FILLED_SPEC)
        self.assertIn("current plan must be approved", self.wf("status", "favorites"))
        self.review_plan(FILLED_PLAN, interactive=True)
        s = self.state()
        self.assertEqual(original, s["baseline"]["implementation"])
        self.assertGreater(s["evidence_revision"]["number"], 1)
        self.assertEqual("A1", s["approvals"]["plan"]["channel"])
        self.assertEqual(["app.py"], s["attributed_history"])
        self.assertIn("S1", self.wf("stage", "favorites", "TESTING", expect=1))
        self.assertNotIn("| AC-1 | Passed", (self.task / "verification.md").read_text())
        self.assertEqual("Partially Completed", json.loads(self.wf("outcome", "favorites", "--json"))["max"])
        self.wf("preflight", "favorites")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        self.assertIn("is stale", self.wf("stage", "favorites", "AUDIT", expect=1))
        self.wf("run", "favorites", "unit")
        v = self.task / "verification.md"
        v.write_text(v.read_text().replace("|------|--------|----------|\n", "|------|--------|----------|\n" + MATRIX_ROWS))
        self.wf("stage", "favorites", "AUDIT")
        self.assertIn("Cannot move", self.wf("stage", "favorites", "FINAL_REPORT", expect=1))
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
        self.wf("stage", "favorites", "FINAL_REPORT")
        self.write(".ai-dev-workflow/tasks/favorites/report.md", FILLED_REPORT.format(status="Completed"))
        self.wf("close", "favorites")

    def test_identical_approval_keeps_evidence_and_uncommitted_scope(self):
        self.to_implementation()
        self.implement_and_test()
        before = self.state()
        self.wf("stage", "favorites", "PLANNING", "--reason", "Review identical plan")
        self.review_plan(FILLED_PLAN)
        self.assertEqual(before["evidence_revision"], self.state()["evidence_revision"])
        self.assertEqual(before["baseline"]["implementation"], self.state()["baseline"]["implementation"])
        self.assertEqual(before["progress"], self.state()["progress"])
        self.wf("stage", "favorites", "TESTING")
        self.wf("stage", "favorites", "AUDIT")

    def test_interruption_blocks_gates_and_retries_same_artifact(self):
        self.to_implementation()
        self.implement_and_test()
        old = self.state()
        self.wf("stage", "favorites", "PLANNING", "--reason", "Revise the plan")
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN.replace("Add the favorites", "Verify the favorites"))
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        real_write = evidence.write_text

        def interrupt(path, text):
            if path.name == "audit.md":
                raise OSError("synthetic interruption")
            real_write(path, text)

        with mock.patch.object(evidence, "write_text", side_effect=interrupt):
            with self.assertRaises(OSError):
                api.approve(repo=self.repo, task="favorites", document="plan", evidence="Fixture renewal.",
                            agent="test-agent")
        self.assertIn("evidence_pending", self.state())
        self.assertIn("renewal is incomplete", self.wf("stage", "favorites", "TESTING", expect=1))
        self.assertIn("renewal is incomplete", self.wf("preflight", "favorites", expect=1))
        self.wf("approve", "favorites", "plan", "--evidence", "Fixture renewal.")
        self.assertNotIn("evidence_pending", self.state())
        self.assertEqual(old["baseline"]["implementation"], self.state()["baseline"]["implementation"])
        self.assertEqual(1, len(list((self.task / "evidence-history").glob("revision-*.json"))))
        self.assertIn("S1", self.wf("stage", "favorites", "TESTING", expect=1))

    def test_renewal_retains_unresolved_findings_and_requires_current_report(self):
        self.to_implementation()
        self.implement_and_test()
        self.wf("stage", "favorites", "AUDIT")
        old = FINDINGS_HEADER + '| F-1 | Important | C | Problem | app.py | Open | Needs review |\n'
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings=old))
        self.wf("stage", "favorites", "PLANNING", "--reason", "Change the implementation plan")
        self.review_plan(FILLED_PLAN.replace("Add the favorites", "Verify the favorites"))
        self.assertIn("| F-1 | Important", (self.task / "audit.md").read_text())
        self.wf("preflight", "favorites")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        self.wf("run", "favorites", "unit")
        v = self.task / "verification.md"
        v.write_text(v.read_text().replace("|------|--------|----------|\n", "|------|--------|----------|\n" + MATRIX_ROWS))
        self.wf("stage", "favorites", "AUDIT")
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
        self.assertIn("Historical unresolved finding F-1", self.wf("stage", "favorites", "FINAL_REPORT", expect=1))
        fixed = old.replace("Open | Needs review", "Fixed | Verified by unit")
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings=fixed))
        self.wf("stage", "favorites", "FINAL_REPORT")
        self.write(".ai-dev-workflow/tasks/favorites/report.md", FILLED_REPORT.format(status="Completed"))
        audit = self.task / "audit.md"
        audit.write_text(audit.read_text() + "\nAmended after the report gate.\n")
        self.assertIn("Final report evidence changed", self.wf("close", "favorites", expect=1))
        self.assertIn("Final report evidence changed", self.wf("outcome", "favorites"))

    def test_fixing_source_change_keeps_the_matrix_and_downgrades_judgment_rows(self):
        # F2.5.3 deviation D-1: this test pinned the old reset of the whole matrix on a code-only change (FR-4).
        self.to_implementation()
        self.implement_and_test()
        self.wf("stage", "favorites", "AUDIT")
        self.wf("stage", "favorites", "FIXING", "--reason", "Correct observed behavior")
        self.wf("preflight", "favorites")
        self.write("app.py", "FAVORITES = set()\nprint('changed during fixing')\n")
        self.wf("stage", "favorites", "TESTING", "--reason", "re-test the fix")
        text = (self.task / "verification.md").read_text()
        self.assertNotIn("| AC-1 | Passed", text)
        self.assertIn("| AC-1 | Not Verified | unit check `unit` [Not Verified by the engine: the code changed", text)
        self.assertIn("| DW-1 | Not Verified | inspection of app.py [Not Verified by the engine", text)
        self.assertNotIn("| Passed |", text.split("## Acceptance matrix", 1)[1].split("## Behavioral", 1)[0])
        self.assertEqual(1, len(list((self.task / "evidence-history").glob("review-*.json"))))
        self.wf("run", "favorites", "unit")
        self.wf("stage", "favorites", "AUDIT")  # the rows exist; Not Verified rows cap the outcome, never pass it

    def test_changed_working_plan_blocks_final_report(self):
        self.to_implementation()
        self.implement_and_test()
        self.wf("stage", "favorites", "AUDIT")
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN.replace("Add a favorites", "Change a favorites"))
        self.assertIn("plan.md changed", self.wf("stage", "favorites", "FINAL_REPORT", expect=1))

    def test_builtin_read_of_a_record_file_is_a_verification_input(self):
        self.to_implementation()
        self.implement_and_test()
        cfg = self.repo / ".ai-dev-workflow/config.json"
        c = json.loads(cfg.read_text())
        c["checks"].append({"id": "parity", "builtin": "json-key-parity", "required": True,
                            "files": [".ai-dev-workflow/ui-test.json"]})
        cfg.write_text(json.dumps(c))
        self.write(".ai-dev-workflow/ui-test.json", '{"first": true}')
        self.wf("run", "favorites", "parity")
        self.write(".ai-dev-workflow/ui-test.json", '{"second": true}')
        self.assertIn("Required check 'parity' is stale", self.wf("status", "favorites"))

    def test_template_drift_invalidates_audit_even_without_required_checks(self):
        self.init(checks=[])
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.wf("approve", "favorites", "spec", "--evidence", "Fixture spec approved")
        self.review_plan(FILLED_PLAN)
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        v = self.task / "verification.md"
        v.write_text(v.read_text().replace("|------|--------|----------|\n", "|------|--------|----------|\n" + MATRIX_ROWS))
        self.wf("stage", "favorites", "AUDIT")
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
        cfg = json.loads((self.repo / ".ai-dev-workflow/config.json").read_text())
        template = self.repo / cfg["spec_template"]
        template.write_text(template.read_text() + "\nAdditional verification context.\n")
        self.assertIn("Acceptance evidence inputs changed", self.wf("stage", "favorites", "FINAL_REPORT", expect=1))

    def test_archive_hash_survives_outer_crlf_conversion(self):
        self.to_implementation()
        self.implement_and_test()
        self.wf("stage", "favorites", "PLANNING", "--reason", "Revise the plan")
        self.review_plan(FILLED_PLAN.replace("Add the favorites", "Verify the favorites"))
        archive, = (self.task / "evidence-history").glob("revision-*.json")
        archive.chmod(0o600)
        archive.write_bytes(archive.read_bytes().replace(b"\n", b"\r\n"))
        self.wf("preflight", "favorites")

    def test_required_check_identity_and_supplemental_runs(self):
        self.to_implementation()
        self.implement_and_test()
        cfg = self.repo / ".ai-dev-workflow/config.json"
        c = json.loads(cfg.read_text())
        definition, = c["checks"]
        self.write(".ai-dev-workflow/check-input.txt", "first")
        definition.update(accepts_args=True, inputs=[".ai-dev-workflow/check-input.txt"])
        cfg.write_text(json.dumps(c))
        self.assertIn("is stale", self.wf("stage", "favorites", "AUDIT", expect=1))
        self.wf("run", "favorites", "unit", "--", "subset")
        self.assertIn("is stale", self.wf("stage", "favorites", "AUDIT", expect=1))
        self.wf("run", "favorites", "unit")
        for key, value in (("command", f'"{PY}" -c "print(2)"'), ("parser", "dart-analyzer"),
                           ("fail_on", ["new"]), ("timeout_s", 12), ("when", "other")):
            previous = definition.get(key)
            definition[key] = value
            cfg.write_text(json.dumps(c))
            self.assertIn("is stale", self.wf("stage", "favorites", "AUDIT", expect=1))
            if previous is None:
                definition.pop(key)
            else:
                definition[key] = previous
        cfg.write_text(json.dumps(c))
        self.write(".ai-dev-workflow/check-input.txt", "changed")
        self.assertIn("is stale", self.wf("stage", "favorites", "AUDIT", expect=1))
        before = len(self.state()["checks"])

        def changed(*_args, **_kwargs):
            self.write(".ai-dev-workflow/check-input.txt", "changed during check")
            return 0, "result", 0, None

        with mock.patch.object(api, "execute", side_effect=changed):
            with self.assertRaisesRegex(WorkflowError, "inputs changed"):
                api.run_check(repo=self.repo, task="favorites", check="unit", agent="test-agent")
        self.assertEqual(before, len(self.state()["checks"]))


    def test_analyzer_baseline_survives_definition_changes_and_legacy_records(self):
        self.write("analyzer.py", "print('warning \u2022 Old problem \u2022 lib/a.dart:1:1 \u2022 old_code')\n"
                                  "print('1 issue found.')\nraise SystemExit(1)\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "analyzer fixture")
        self.init(checks=[{"id": "analyze", "command": f'"{PY}" analyzer.py', "parser": "dart-analyzer",
                           "required": True}])
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.wf("approve", "favorites", "spec", "--evidence", "Fixture spec approved")
        self.review_plan(FILLED_PLAN)
        self.wf("run", "favorites", "analyze", "--baseline")
        cfg = self.repo / ".ai-dev-workflow/config.json"
        c = json.loads(cfg.read_text())
        c["checks"][0]["timeout_s"] = 33
        cfg.write_text(json.dumps(c))
        self.assertNotIn("analyzer_definition", self.state()["baseline"])
        self.assertIn("preexisting", self.wf("run", "favorites", "analyze"))
        self.assertIn("cannot be replaced", self.wf("run", "favorites", "analyze", "--baseline", expect=1))

    def test_blocked_can_be_recorded_when_a_declared_input_is_unreadable(self):
        self.to_implementation()
        cfg = self.repo / ".ai-dev-workflow/config.json"
        c = json.loads(cfg.read_text())
        c["checks"][0]["inputs"] = ["absent.txt"]
        cfg.write_text(json.dumps(c))
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        self.assertIn("'absent.txt'", self.wf("run", "favorites", "unit", expect=1))
        self.wf("run", "favorites", "unit", "--blocked", "The input is not available here")
        v = self.task / "verification.md"
        v.write_text(v.read_text().replace("|------|--------|----------|\n", "|------|--------|----------|\n" + MATRIX_ROWS))
        self.wf("stage", "favorites", "AUDIT")
        self.write("absent.txt", "now present")
        self.assertIn("Cannot move", self.wf("stage", "favorites", "FINAL_REPORT", expect=1))

    def test_supplemental_failure_blocks_until_a_new_full_run(self):
        self.to_implementation()
        cfg = self.repo / ".ai-dev-workflow/config.json"
        c = json.loads(cfg.read_text())
        c["checks"][0]["accepts_args"] = True
        cfg.write_text(json.dumps(c))
        self.implement_and_test()
        with mock.patch.object(api, "execute", return_value=(1, "slow case failed", 0, None)):
            self.wf("run", "favorites", "unit", "--", "slow_case", expect=1)
        self.assertIn("Cannot move", self.wf("stage", "favorites", "AUDIT", expect=1))
        self.wf("run", "favorites", "unit")
        self.wf("stage", "favorites", "AUDIT")

    def test_rerun_output_and_decisions_do_not_discard_review_evidence(self):
        self.to_implementation()
        self.implement_and_test()
        self.wf("stage", "favorites", "AUDIT")
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
        with mock.patch.object(api, "execute", return_value=(0, "done in 9.87s", 0, None)):
            self.wf("run", "favorites", "unit")
        self.wf("decision", "favorites", "--text", "Use blue", "--evidence", "blue please")
        self.wf("stage", "favorites", "FINAL_REPORT")

    def test_engine_change_stales_builtin_results(self):
        self.init(checks=[{"id": "rules", "builtin": "rule-scan", "required": True}])
        self.new_task()
        cfg = json.loads((self.repo / ".ai-dev-workflow/config.json").read_text())
        check, = cfg["checks"]
        before = evidence.check_input_identity(self.repo, cfg, check)
        plain = evidence.check_input_identity(self.repo, cfg, {"id": "unit", "command": "true"})
        with mock.patch.object(evidence, "engine_digest", return_value="other engine"):
            self.assertNotEqual(before, evidence.check_input_identity(self.repo, cfg, check))
            self.assertEqual(plain, evidence.check_input_identity(self.repo, cfg, {"id": "unit", "command": "true"}))

    def test_interruption_before_the_pending_marker_can_still_be_retried(self):
        self.to_implementation()
        self.implement_and_test()
        self.wf("stage", "favorites", "PLANNING", "--reason", "Revise the plan")
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN.replace("Add the favorites", "Verify the favorites"))
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        with mock.patch.object(evidence, "save_state", side_effect=OSError("synthetic interruption")):
            with self.assertRaises(OSError):
                api.approve(repo=self.repo, task="favorites", document="plan", evidence="Fixture renewal.",
                            agent="test-agent")
        self.assertNotIn("evidence_pending", self.state())
        self.wf("run", "favorites", "unit")
        self.wf("approve", "favorites", "plan", "--evidence", "Fixture renewal.")
        history = self.task / "evidence-history"
        self.assertEqual(1, len(list(history.glob("revision-*.interrupted-*.json"))))
        self.wf("preflight", "favorites")

    def test_unbound_legacy_task_reenters_testing_without_crashing(self):
        self.to_implementation()
        self.implement_and_test()
        state = self.state()
        for key in ("evidence_revision", "matrix_context"):
            state.pop(key)
        (self.task / "state.json").write_text(json.dumps(state))
        self.wf("stage", "favorites", "FIXING", "--reason", "Legacy task")
        self.wf("stage", "favorites", "TESTING", "--reason", "Legacy task")
        self.assertNotIn("matrix_context", self.state())
        self.wf("stage", "favorites", "FIXING", "--reason", "Legacy task")
        self.write("app.py", "FAVORITES = set()  # changed\n")
        self.wf("stage", "favorites", "TESTING", "--reason", "Legacy task")
        self.assertIn("unbound", self.wf("stage", "favorites", "AUDIT", expect=1))

    def test_optional_check_evidence_is_retired_when_its_declared_input_changes(self):
        self.to_implementation()
        cfg = self.repo / ".ai-dev-workflow/config.json"
        c = json.loads(cfg.read_text())
        c["checks"].append({"id": "flow", "command": f'"{PY}" -c "print(2)"', "required": False,
                            "inputs": [".ai-dev-workflow/flow-fixture.json"]})
        cfg.write_text(json.dumps(c))
        self.write(".ai-dev-workflow/flow-fixture.json", '{"case": 1}')
        self.wf("preflight", "favorites")
        self.write("app.py", "FAVORITES = set()\n")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        self.wf("run", "favorites", "unit")
        self.wf("run", "favorites", "flow")
        v = self.task / "verification.md"
        rows = MATRIX_ROWS.replace("unit check `unit` |", "optional check `flow` |", 1)

        def fill():
            v.write_text(v.read_text().replace("|------|--------|----------|\n", "|------|--------|----------|\n" + rows))

        fill()
        self.wf("stage", "favorites", "AUDIT")
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
        self.write(".ai-dev-workflow/flow-fixture.json", '{"case": 2}')
        self.assertIn("Cannot move", self.wf("stage", "favorites", "FINAL_REPORT", expect=1))
        self.assertNotEqual("Completed", json.loads(self.wf("outcome", "favorites", "--json"))["max"])
        self.wf("stage", "favorites", "TESTING", "--reason", "The fixture changed")
        self.assertNotIn("| AC-1 | Passed", v.read_text())
        fill()
        self.assertIn("'flow' is stale", self.wf("stage", "favorites", "AUDIT", expect=1))
        c["checks"][-1]["accepts_args"] = True
        cfg.write_text(json.dumps(c))
        self.wf("run", "favorites", "flow", "--", "subset")
        self.assertIn("'flow' is stale", self.wf("stage", "favorites", "AUDIT", expect=1))
        self.wf("run", "favorites", "unit")
        self.wf("run", "favorites", "flow")
        self.wf("stage", "favorites", "FIXING", "--reason", "Definition changed")
        self.wf("stage", "favorites", "TESTING", "--reason", "Record rows again")
        fill()
        self.wf("stage", "favorites", "AUDIT")
        c["checks"].append({"id": "parity", "builtin": "json-key-parity", "required": False, "files": ["./en.json"]})
        cfg.write_text(json.dumps(c))
        self.wf("stage", "favorites", "TESTING", "--reason", "An invalid optional check does not stop the task")

    def test_legacy_closed_task_loads_unchanged(self):
        self.to_implementation()
        self.implement_and_test()
        self.wf("stage", "favorites", "AUDIT")
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
        self.wf("stage", "favorites", "FINAL_REPORT")
        self.write(".ai-dev-workflow/tasks/favorites/report.md", FILLED_REPORT.format(status="Completed"))
        self.wf("close", "favorites")
        state = self.state()
        for key in ("evidence_revision", "matrix_context", "audit_context", "report_context"):
            state.pop(key)
        for entry in [*state["progress"].values(), *state["checks"]]:
            for key in ("generation", "definition", "invocation", "supplemental"):
                entry.pop(key, None)
        (self.task / "state.json").write_text(json.dumps(state))
        before = {p: p.read_bytes() for p in self.task.rglob("*") if p.is_file()}
        self.assertEqual("Completed", json.loads(self.wf("outcome", "favorites", "--json"))["max"])
        self.wf("status", "favorites")
        self.wf("check")
        self.assertEqual(before, {p: p.read_bytes() for p in self.task.rglob("*") if p.is_file()})

    def test_replaced_legacy_implementation_baseline_cannot_claim_completion(self):
        self.to_implementation()
        self.implement_and_test()
        state = self.state()
        state.pop("evidence_revision")
        state["history"].append(next(e for e in state["history"]
                                     if e.get("to") == "IMPLEMENTATION" and e.get("reason") == "plan approved"))
        (self.task / "state.json").write_text(json.dumps(state))
        original = state["baseline"]["implementation"]
        self.assertIn("cannot be established", self.wf("scope", "favorites"))
        self.wf("stage", "favorites", "PLANNING", "--reason", "Renew after upgrade")
        self.review_plan(FILLED_PLAN)
        self.assertTrue(self.state()["baseline_scope_uncertain"])
        self.assertEqual(original, self.state()["baseline"]["implementation"])
        self.wf("preflight", "favorites")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")
        self.wf("run", "favorites", "unit")
        v = self.task / "verification.md"
        v.write_text(v.read_text().replace("|------|--------|----------|\n", "|------|--------|----------|\n" + MATRIX_ROWS))
        self.wf("stage", "favorites", "AUDIT")
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", FILLED_AUDIT.format(findings="No findings."))
        self.wf("stage", "favorites", "FINAL_REPORT")
        self.write(".ai-dev-workflow/tasks/favorites/report.md", FILLED_REPORT.format(status="Completed"))
        self.assertIn("evidence allows at most", self.wf("close", "favorites", expect=1))
        out = json.loads(self.wf("outcome", "favorites", "--json"))
        self.assertEqual("Partially Completed", out["max"])
        self.assertIn("cannot be established", " ".join(out["reasons"]))

    def test_interrupted_final_save_blocks_gates_and_retries(self):
        self.to_implementation()
        self.implement_and_test()
        self.wf("stage", "favorites", "PLANNING", "--reason", "Revise the plan")
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", FILLED_PLAN.replace("Add the favorites", "Verify the favorites"))
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        record = self.task / "verification.md"
        record.write_bytes(record.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))  # as on Windows
        matrix = record.read_bytes().decode("utf-8")  # the archive keeps the bytes as they were
        approved = {p.name: p.read_bytes() for p in (self.task / "approved").iterdir()}
        with mock.patch.object(api, "save_state", side_effect=OSError("synthetic interruption")):
            with self.assertRaises(OSError):
                api.approve(repo=self.repo, task="favorites", document="plan", evidence="Fixture renewal.",
                            agent="test-agent")
        self.assertIn("evidence_pending", self.state())
        self.assertIn("renewal is incomplete", self.wf("stage", "favorites", "TESTING", expect=1))
        self.wf("approve", "favorites", "plan", "--evidence", "Fixture renewal.")
        self.assertNotIn("evidence_pending", self.state())
        self.wf("preflight", "favorites")
        archive, = (self.task / "evidence-history").glob("revision-*.json")
        self.assertEqual(matrix, json.loads(archive.read_text(encoding="utf-8"))["records"]["verification.md"])
        for name, content in approved.items():
            self.assertEqual(content, (self.task / "approved" / name).read_bytes())

if __name__ == "__main__":
    unittest.main()
