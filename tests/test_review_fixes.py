"""F2.5.3 independent-review fixes: each guard has a case that fails without it."""
from __future__ import annotations

from helpers import PY
from test_scoped_freshness import CHECKS, ScopedCase
from test_shared_run import SharedCase
from aidw import api
from aidw.core import gates, scope


class ReviewFixesScoped(ScopedCase):
    def test_a_failed_supplemental_run_on_the_same_scoped_inputs_survives_an_unrelated_edit(self):  # I2, EC-8
        checks = [dict(CHECKS[0], accepts_args=True, command=f'"{PY}" -c "import sys; sys.exit(len(sys.argv) - 1)"'), CHECKS[1]]
        self.setup_scoped(checks=checks)
        self.wf("run", "favorites", "unit", "x", expect=1)
        for edit in (False, True):
            if edit:
                self.write("README.md", "outside every declaration\n")
            root, cfg, state = api._task(self.repo, "favorites")
            rows = {c["id"]: (r, f) for c, r, f in gates.check_freshness(root, state, cfg)}
            self.assertEqual("fresh", rows["unit"][1])
            self.assertEqual("failed", rows["unit"][0]["status"], f"edit={edit}")

    def test_a_not_applicable_result_stays_fresh_for_a_scoped_check(self):  # I3
        checks = [CHECKS[0], dict(CHECKS[1], when="docs change")]
        self.setup_scoped(checks=checks)
        self.wf("run", "favorites", "docs", "--not-applicable", "no docs change in this task")
        self.assertEqual("fresh", self.freshness()["docs"])

    def test_a_shared_entry_without_a_task_is_stale(self):  # M6, FR-7
        self.setup_scoped(declare=False)
        state = self.state()
        entry = state["checks"][0]
        entry.pop("task", None)
        entry["shared_execution"] = {"run": "r", "tasks": ["favorites"], "origin": "favorites"}
        import json
        (self.task / "state.json").write_text(json.dumps(state, indent=2))
        self.assertEqual("stale", self.freshness()["unit"])

    def test_secret_like_environment_names_are_refused(self):  # I5
        self.setup_scoped(declare=False)
        for name in ("DB_PASSWORD", "API_TOKEN", "AWS_SECRET_ACCESS_KEY", "GITHUB_TOKEN", "PASSWD"):
            out = self.declare(extra=["--env", f"unit={name}"], expect=1)
            self.assertIn("looks like it holds a secret", out)

    def test_glob_matching_is_linear_and_covers_newline_names(self):  # M1, M2
        import time
        self.assertFalse(scope.safe_pattern("**/" * 30 + "x"))
        started = time.monotonic()
        self.assertFalse(scope.matches("**/**/**/**/x", "a/" * 40 + "y"))
        self.assertLess(time.monotonic() - started, 2)
        self.assertTrue(scope.matches("**", "dir/odd\nname.txt"))
        self.assertFalse(scope.matches("*.md", "a.md\n"))


class ReviewFixesShared(SharedCase):
    def test_a_check_with_a_parser_cannot_be_shared(self):  # I1
        self.init(checks=self.checks() + [{"id": "lint", "name": "lint", "required": True, "parser": "dart-analyzer",
                                           "command": f'"{PY}" -c "print(1)"'}])
        for slug in ("alpha", "bravo"):
            self.build(slug)
        out = self.wf("run", "bravo", "lint", "--also", "alpha", expect=1)
        self.assertIn("does not take a check with a parser", out)
