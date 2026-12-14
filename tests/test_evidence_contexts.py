"""F2.5.3 evidence contexts and acceptance rows: components, refusals that name what changed, rows kept in place and
the reconfirmation token (FR-2 to FR-6, EC-24, EC-27 to EC-30, EC-33, EC-38, EC-42)."""
from __future__ import annotations

import json
import unittest

from helpers import FILLED_PLAN, FILLED_SPEC, PY, WorkflowTestCase
from aidw.core import rows as rows_core

CHECKS = [{"id": "unit", "name": "unit", "command": f'"{PY}" -c "print(1)"', "required": True},
          {"id": "privacy", "name": "privacy", "command": f'"{PY}" -c "print(2)"', "required": True}]
ROWS = ["| AC-1 | Passed | check:unit |",
        "| EC-1 | Passed | check:unit; inspection of the revert path |",
        "| DW-1 | Passed | inspection of app.py |",
        "| DW-2 | Passed | check:privacy |"]
NOTE = "[Not Verified by the engine: the code changed"


class ContextCase(WorkflowTestCase):
    def to_testing(self, rows=ROWS, checks=None, run=True, after_init=None) -> None:
        if checks is None and run and after_init is None:
            from helpers import use_seed
            use_seed(self, ("context-testing", tuple(rows)), lambda: self._context(rows, checks, run, after_init))
        else:
            self._context(rows, checks, run, after_init)

    def _context(self, rows, checks, run, after_init):
        self.init(checks=checks or CHECKS)
        if after_init:
            after_init()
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
        if run:
            for check in (checks or CHECKS):
                self.wf("run", "favorites", check["id"])
        self.put_rows(rows)

    def put_rows(self, rows) -> None:
        path = self.task / "verification.md"
        text = path.read_text(encoding="utf-8")
        head, _, tail = text.partition("|------|--------|----------|\n")
        tail_lines = tail.split("\n")
        while tail_lines and tail_lines[0].startswith("|"):
            tail_lines.pop(0)
        path.write_text(head + "|------|--------|----------|\n" + "\n".join(rows) + "\n" + "\n".join(tail_lines), encoding="utf-8")

    def matrix(self) -> str:
        text = (self.task / "verification.md").read_text(encoding="utf-8")
        return text.split("## Acceptance matrix", 1)[1].split("## Behavioral", 1)[0]

    def edit_row(self, item: str, old: str, new: str) -> None:
        path = self.task / "verification.md"
        lines = path.read_text(encoding="utf-8").split("\n")
        lines = [line.replace(old, new) if line.startswith(f"| {item} |") else line for line in lines]
        path.write_text("\n".join(lines), encoding="utf-8")

    def fp10(self) -> str:
        from aidw.infra.gitutil import code_fingerprint
        return code_fingerprint(self.repo)[:10]

    def cycles(self) -> int:
        return max(0, sum(1 for e in self.state()["history"] if e.get("event") == "stage" and e.get("to") == "TESTING") - 1)

    def change_code(self, text: str = "print('changed')\n") -> None:
        self.write("app.py", "FAVORITES = set()\n" + text)

    def rerun(self) -> None:
        self.wf("run", "favorites", "unit")
        self.wf("run", "favorites", "privacy")


class RowClassificationTest(unittest.TestCase):
    def test_only_a_valid_leading_reference_without_judgment_text_is_check_backed(self):
        expected = {"check:unit": "check-backed", "check:unit passed on the current code": "check-backed",
                    "check:unit; check:privacy": "check-backed",
                    "check:unit; inspection of app.py": "mixed", "inspection of app.py": "judgment-based",
                    "see check:unit": "judgment-based", "check:": "judgment-based", "check: unit": "judgment-based",
                    "check:unit and reviewed by the owner": "judgment-based", "manual check:unit": "judgment-based",
                    "check:unit confirmed-at:abcdef0123": "judgment-based", "": "judgment-based",
                    "check:unit; check:": "mixed", "unit passed": "judgment-based", "check:a b; check:": "mixed"}
        for text, kind in expected.items():
            self.assertEqual(kind, rows_core.classify(text), text)

    def test_ambiguous_text_is_judgment(self):
        for text in ("check:unit/extra", "check:unit:other", "check:unit, inspected", "CHECK-UNIT", "checks: unit"):
            self.assertNotEqual("check-backed", rows_core.classify(text), text)

    def test_the_token_must_be_exactly_ten_lowercase_hexadecimal_characters_of_the_fingerprint(self):
        fp = "a1b2c3d4e5" + "0" * 54
        self.assertTrue(rows_core.has_token("inspection confirmed-at:a1b2c3d4e5", fp))
        for bad in ("confirmed-at:a1b2c3d4e", "confirmed-at:a1b2c3d4e50", "confirmed-at:A1B2C3D4E5",
                    "confirmed-at: a1b2c3d4e5", "xconfirmed-at:a1b2c3d4e5", "confirmed-at:b1b2c3d4e5"):
            self.assertFalse(rows_core.has_token(bad, fp), bad)
        self.assertFalse(rows_core.has_token("confirmed-at:a1b2c3d4e5", "A1B2C3D4E5" + "0" * 54))
        self.assertEqual("confirmed-at:a1b2c3d4e5", rows_core.token_for(fp))

    def test_downgrade_keeps_check_backed_rows_and_never_writes_passed(self):
        from aidw.records.markdown import Doc
        text = "| Item | Status | Evidence |\n|---|---|---|\n" + "\n".join(ROWS) + "\n| DW-3 | Failed | inspection |\n"
        lines, changed = rows_core.downgrade_rows(text.split("\n"), Doc(text).find_table("item", "status"), "[marker]")
        self.assertEqual(["EC-1", "DW-1"], changed)
        self.assertIn("| AC-1 | Passed | check:unit |", lines)
        self.assertIn("| EC-1 | Not Verified | check:unit; inspection of the revert path [marker] |", lines)
        self.assertIn("| DW-3 | Failed | inspection |", lines)
        self.assertEqual(2, sum("Passed" in line for line in lines))


class CodeOnlyChangeTest(ContextCase):
    def test_every_row_check_backed_needs_no_token_and_no_cycle(self):  # EC-27, AC-5
        self.to_testing(["| AC-1 | Passed | check:unit |", "| EC-1 | Passed | check:unit |",
                         "| DW-1 | Passed | check:unit passed |", "| DW-2 | Passed | check:privacy |"])
        before = (self.task / "verification.md").read_text()
        self.change_code()
        self.wf("stage", "favorites", "AUDIT", expect=1)       # stale checks still refuse (EC-24)
        self.rerun()
        self.wf("stage", "favorites", "AUDIT")
        self.assertEqual(0, self.cycles())
        self.assertEqual(before.split("<!-- aidw:checks:end -->")[1], (self.task / "verification.md").read_text().split("<!-- aidw:checks:end -->")[1])

    def test_judgment_and_mixed_rows_are_refused_by_name_with_the_exact_token_then_accepted(self):  # EC-28, AC-5
        self.to_testing()
        self.change_code()
        self.rerun()
        out = self.wf("stage", "favorites", "AUDIT", expect=1)
        for needle in ("EC-1: this mixed", "DW-1: this judgment-based", f"confirmed-at:{self.fp10()}", "never replaces a check",
                       "2 changed file(s)" if False else "changed file(s): app.py"):
            self.assertIn(needle, out)
        self.assertNotIn("AC-1:", out)
        self.assertNotIn("DW-2:", out)
        before = (self.task / "verification.md").read_text()
        token = f"confirmed-at:{self.fp10()}"
        self.edit_row("EC-1", "inspection of the revert path", f"inspection of the revert path {token}")
        self.edit_row("DW-1", "inspection of app.py", f"inspection of app.py {token}")
        self.wf("stage", "favorites", "AUDIT")
        self.assertEqual(0, self.cycles())
        self.assertEqual("AUDIT", self.state()["stage"])
        self.assertNotEqual(before, (self.task / "verification.md").read_text())  # only the agent's edit

    def test_a_stale_wrong_or_malformed_token_grants_nothing(self):
        self.to_testing()
        self.change_code()
        self.rerun()
        for bad in ("confirmed-at:0000000000", f"confirmed-at:{self.fp10().upper()}", f"confirmed-at: {self.fp10()}",
                    f"confirmed-at:{self.fp10()[:9]}"):
            self.edit_row("EC-1", "inspection of the revert path", f"inspection of the revert path {bad}")
            self.edit_row("DW-1", "inspection of app.py", f"inspection of app.py {bad}")
            self.assertIn("this", self.wf("stage", "favorites", "AUDIT", expect=1))  # mutation-witness
            self.edit_row("EC-1", f"inspection of the revert path {bad}", "inspection of the revert path")
            self.edit_row("DW-1", f"inspection of app.py {bad}", "inspection of app.py")

    def test_a_token_goes_stale_when_the_code_changes_again(self):
        self.to_testing()
        self.change_code("print('one')\n")
        self.rerun()
        token = f"confirmed-at:{self.fp10()}"
        self.edit_row("EC-1", "inspection of the revert path", f"inspection of the revert path {token}")
        self.edit_row("DW-1", "inspection of app.py", f"inspection of app.py {token}")
        self.change_code("print('two')\n")
        self.rerun()
        self.assertIn(f"confirmed-at:{self.fp10()}", self.wf("stage", "favorites", "AUDIT", expect=1))

    def test_a_token_never_makes_a_stale_check_current(self):
        self.to_testing()
        self.change_code()
        token = f"confirmed-at:{self.fp10()}"
        self.edit_row("EC-1", "inspection of the revert path", f"inspection of the revert path {token}")
        self.edit_row("DW-1", "inspection of app.py", f"inspection of app.py {token}")
        out = self.wf("stage", "favorites", "AUDIT", expect=1)
        self.assertIn("Required check 'unit' is stale", out)

    def test_the_refusal_lists_at_most_twenty_paths_and_the_count(self):
        self.to_testing()
        for n in range(25):
            self.write(f"extra/f{n:02d}.txt", "x\n")
        self.rerun()
        out = self.wf("stage", "favorites", "AUDIT", expect=1)
        self.assertIn("25 changed file(s)", out)
        self.assertIn("extra/f19.txt", out)
        self.assertNotIn("extra/f20.txt", out)
        self.assertIn("…", out)

    def test_an_audit_is_not_current_after_any_change_and_the_refusal_names_the_component(self):  # AC-6, EC-38
        self.to_testing(["| AC-1 | Passed | check:unit |", "| EC-1 | Passed | check:unit |",
                         "| DW-1 | Passed | check:unit passed |", "| DW-2 | Passed | check:privacy |"])
        self.wf("stage", "favorites", "AUDIT")
        self.write("docs/readme.md", "outside every check's concern\n")
        self.write(".ai-dev-workflow/tasks/favorites/audit.md", (self.task / "audit.md").read_text())
        out = self.wf("stage", "favorites", "FINAL_REPORT", expect=1)
        self.assertIn("Audit evidence changed since review started: code", out)
        self.assertIn("1 changed file(s): docs/readme.md", out)
        self.assertIn("for reference only", out)


class RetiredReentryTest(ContextCase):
    def reenter(self) -> None:
        self.wf("stage", "favorites", "AUDIT") if self.state()["stage"] == "TESTING" else None
        self.wf("stage", "favorites", "FIXING", "--reason", "fix")
        self.wf("stage", "favorites", "TESTING", "--reason", "retest")

    def test_a_code_only_change_downgrades_judgment_rows_keeps_check_backed_rows_and_archives(self):  # AC-4
        self.to_testing()
        self.change_code()
        self.rerun()
        token = f"confirmed-at:{self.fp10()}"
        for item, text in (("EC-1", "inspection of the revert path"), ("DW-1", "inspection of app.py")):
            self.edit_row(item, text, f"{text} {token}")
        self.wf("stage", "favorites", "AUDIT")
        self.wf("stage", "favorites", "FIXING", "--reason", "fix")
        self.change_code("print('fixed')\n")
        self.wf("stage", "favorites", "TESTING", "--reason", "retest")
        matrix = self.matrix()
        self.assertIn("| AC-1 | Passed | check:unit |", matrix)
        self.assertIn("| DW-2 | Passed | check:privacy |", matrix)
        self.assertIn("| EC-1 | Not Verified | check:unit; inspection of the revert path", matrix)  # mutation-witness
        self.assertIn("| DW-1 | Not Verified | inspection of app.py", matrix)
        self.assertIn(NOTE, matrix)
        self.assertEqual(1, len(list((self.task / "evidence-history").glob("review-*.json"))))
        archived = json.loads(next((self.task / "evidence-history").glob("review-*.json")).read_text())
        self.assertIn("| DW-1 | Passed |", archived["verification.md"])
        self.assertNotIn("Passed", [ln.split("|")[2].strip() for ln in matrix.splitlines() if ln.startswith("| EC-1") or ln.startswith("| DW-1")])

    def test_the_check_table_shows_exactly_the_fresh_results_and_no_result_is_removed(self):  # AC-3
        self.to_testing()
        self.wf("stage", "favorites", "AUDIT") if False else None
        self.change_code()
        self.wf("run", "favorites", "unit")      # unit is fresh at the new code, privacy is stale
        token = f"confirmed-at:{self.fp10()}"
        for item, text in (("EC-1", "inspection of the revert path"), ("DW-1", "inspection of app.py")):
            self.edit_row(item, text, f"{text} {token}")
        self.wf("run", "favorites", "privacy")
        self.wf("stage", "favorites", "AUDIT")
        self.wf("stage", "favorites", "FIXING", "--reason", "fix")
        self.write("docs/note.md", "x\n")
        self.wf("run", "favorites", "unit")        # unit fresh again; privacy now stale
        results_before = len(self.state()["checks"])
        self.wf("stage", "favorites", "TESTING", "--reason", "retest")
        text = (self.task / "verification.md").read_text()
        table = text.split("<!-- aidw:checks:start -->")[1].split("<!-- aidw:checks:end -->")[0]
        self.assertIn("| unit |", table)
        self.assertNotIn("| privacy |", table)
        self.assertEqual(results_before, len(self.state()["checks"]))
        out = self.wf("run", "favorites", "unit")
        self.assertIn("already had a current passing result", out)  # the note; the run still happens

    def test_a_definition_change_archives_and_resets_everything_as_before(self):
        self.to_testing()
        cfg = self.repo / ".ai-dev-workflow" / "config.json"
        data = json.loads(cfg.read_text())
        data["checks"][0]["timeout_s"] = 1700
        cfg.write_text(json.dumps(data))
        out = self.wf("stage", "favorites", "AUDIT", expect=1)
        self.assertIn("Acceptance evidence inputs changed: definitions", out)
        self.assertIn("archived and reset", out)
        self.wf("stage", "favorites", "FIXING", "--reason", "definition changed")
        self.wf("stage", "favorites", "TESTING", "--reason", "retest")
        self.assertNotIn("| AC-1 |", self.matrix())

    def test_an_older_engine_context_is_not_equal_and_names_the_one_cycle(self):  # EC-30
        self.to_testing()
        path = self.task / "state.json"
        state = json.loads(path.read_text())
        for key in ("matrix_components", "matrix_capture"):
            state.pop(key)
        path.write_text(json.dumps(state, indent=2))
        out = self.wf("stage", "favorites", "AUDIT", expect=1) if False else None
        self.change_code()
        self.rerun()
        out = self.wf("stage", "favorites", "AUDIT", expect=1)
        self.assertIn("recorded by an older engine", out)
        self.assertIn("FIXING and re-enter TESTING once", out)
        self.wf("stage", "favorites", "FIXING", "--reason", "record components")
        self.wf("stage", "favorites", "TESTING", "--reason", "retest")
        self.assertIn("binding", self.state()["matrix_components"])


class ComponentTest(ContextCase):
    def test_the_components_are_stored_next_to_the_combined_digest(self):  # AC-2
        self.to_testing()
        state = self.state()
        self.assertEqual({"binding", "definitions", "code"}, set(state["matrix_components"]))
        self.assertEqual(64, len(state["matrix_context"]))
        self.assertLessEqual(len(state["matrix_capture"]["dirty"] or {}), 200)
        self.wf("stage", "favorites", "AUDIT") if False else None

    def test_a_binding_change_is_named(self):
        self.to_testing()
        path = self.task / "state.json"
        state = json.loads(path.read_text())
        state["matrix_components"]["binding"] = "0" * 64
        state["matrix_context"] = "0" * 64
        path.write_text(json.dumps(state, indent=2))
        out = self.wf("stage", "favorites", "AUDIT", expect=1)
        self.assertIn("Acceptance evidence inputs changed: binding", out)
        self.assertIn("Approvals or check definitions changed", out)


if __name__ == "__main__":
    unittest.main()
