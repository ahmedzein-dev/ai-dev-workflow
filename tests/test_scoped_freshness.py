"""F2.5.3 scoped freshness and approved declarations (FR-3, FR-7 to FR-10, EC-1 to EC-8, EC-14, EC-16 to EC-18, EC-22,
EC-32, EC-34 to EC-36, EC-39). Every case that keeps evidence fresh has a paired case that makes it stale."""
from __future__ import annotations

import json

from helpers import PY
from test_evidence_contexts import ContextCase

TOKEN = "ghp_" + "a1B2c3D4e5" * 4  # secret-like; never stored
CHECKS = [{"id": "unit", "name": "unit", "command": f'"{PY}" -c "print(1)"', "required": True},
          {"id": "docs", "name": "docs", "command": f'"{PY}" -c "print(2)"', "required": True}]
WORDS = "Owner: unit depends on lib and pubspec only; docs on the docs folder"


class ScopedCase(ContextCase):
    def setup_scoped(self, checks=None, declare=True, rows=None) -> None:
        from helpers import use_seed
        if checks is None and rows is None:
            use_seed(self, ("scoped", declare), lambda: self._scoped(None, declare, None))
        else:
            self._scoped(checks, declare, rows)

    def _scoped(self, checks, declare, rows):
        self.write("lib/a.dart", "a\n")
        self.write("docs/note.md", "n\n")
        self.write("pubspec.yaml", "name: demo\n")
        import subprocess
        subprocess.run(["git", "-C", str(self.repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "files"], check=True)
        self.to_testing(rows=rows or ["| AC-1 | Passed | check:unit |", "| EC-1 | Passed | check:docs |",
                                      "| DW-1 | Passed | check:unit; check:docs |", "| DW-2 | Passed | check:unit |"],
                        checks=checks or CHECKS, run=False, after_init=self.declare if declare else None)
        for check in (checks or CHECKS):
            self.wf("run", "favorites", check["id"])

    def declare(self, unit="lib/**,pubspec.yaml", docs="docs/**", extra=(), words=WORDS, expect=0) -> str:
        args = ["init", "--update", "--depends-on", f"unit={unit}", "--depends-on", f"docs={docs}", *extra,
                "--evidence", words]
        return self.wf(*args, expect=expect)

    def freshness(self) -> dict:
        from aidw import api
        from aidw.core import gates
        root, cfg, state = api._task(self.repo, "favorites")
        return {c["id"]: f for c, _, f in gates.check_freshness(root, state, cfg)}

    def config(self) -> dict:
        return json.loads((self.repo / ".ai-dev-workflow" / "config.json").read_text())

    def write_config(self, data: dict) -> None:
        (self.repo / ".ai-dev-workflow" / "config.json").write_text(json.dumps(data, indent=2))


class DeclarationTest(ScopedCase):
    def test_an_approved_declaration_is_recorded_with_the_owners_words_and_an_a0_label(self):
        self.setup_scoped(declare=False)
        out = self.declare()
        self.assertIn("A0 attestation", out)
        self.assertIn("not cryptographic proof", out)
        record = self.config()["setup"]["scope_approvals"]["unit"]
        self.assertEqual(("A0", WORDS), (record["channel"], record["words"]))
        self.assertEqual(64, len(record["digest"]))
        self.assertEqual(["lib/**", "pubspec.yaml"], self.config()["checks"][0]["depends_on"])
        self.assertTrue(self.freshness()["unit"] == "stale")  # the declaration changed the definition: run again

    def test_the_owners_words_are_required_bounded_and_scanned(self):
        self.setup_scoped(declare=False)
        self.assertIn("needs --evidence", self.wf("init", "--update", "--depends-on", "unit=lib/**", expect=1))
        self.assertIn("limited to 500", self.declare(words="x" * 501, expect=1))
        self.assertIn("secret", self.declare(words=f"Owner approved {TOKEN}", expect=1).lower())
        self.assertNotIn("scope_approvals", self.config()["setup"])
        self.assertIn("belongs with --depends-on", self.wf("init", "--update", "--evidence", "x", expect=1))

    def test_unsafe_unknown_and_unlisted_declarations_are_refused(self):
        self.setup_scoped(declare=False)
        self.assertIn("unsafe", self.declare(unit="../secrets", expect=1))
        self.assertIn("Unknown check", self.wf("init", "--update", "--depends-on", "nope=lib/**", "--evidence", "ok", expect=1))
        out = self.wf("init", "--update", "--depends-on", "unit=lib/**", "--toolchain", "unit=rustc", "--evidence", "ok", expect=1)
        self.assertIn("no entry in the environment table", out)
        self.assertIn("--depends-on takes ID=", self.wf("init", "--update", "--depends-on", "broken", "--evidence", "ok", expect=1))

    def test_a_check_named_privacy_or_security_needs_the_whole_tree_pattern(self):  # EC-36
        checks = CHECKS + [{"id": "privacy", "name": "privacy scan", "command": f'"{PY}" -c "print(3)"', "required": True}]
        self.setup_scoped(checks=checks, declare=False)
        out = self.wf("init", "--update", "--depends-on", "privacy=lib/**", "--evidence", "ok", expect=1)
        self.assertIn("whole-tree pattern", out)
        self.wf("init", "--update", "--depends-on", "privacy=**", "--evidence", "ok")

    def test_a_builtin_or_parser_check_keeps_the_whole_scope(self):
        checks = CHECKS + [{"id": "rules", "builtin": "rule-scan", "required": True}]
        self.setup_scoped(checks=checks, declare=False)
        self.assertIn("built-in and parser", self.wf("init", "--update", "--depends-on", "rules=lib/**", "--evidence", "ok", expect=1))


class ScopedFreshnessTest(ScopedCase):
    def test_a_change_outside_the_declaration_keeps_the_result_fresh_and_a_change_inside_stales_it(self):
        self.setup_scoped()
        self.assertEqual({"unit": "fresh", "docs": "fresh"}, self.freshness())
        self.write("docs/note.md", "edited\n")                              # EC-3: unrelated to unit
        self.assertEqual({"unit": "fresh", "docs": "stale"}, self.freshness())  # mutation-witness
        self.write("lib/a.dart", "edited\n")
        self.assertEqual({"unit": "stale", "docs": "stale"}, self.freshness())

    def test_renames_and_deletions_inside_the_scope_stale_the_result(self):  # EC-1
        self.setup_scoped()
        (self.repo / "lib" / "a.dart").rename(self.repo / "lib" / "b.dart")
        self.assertEqual("stale", self.freshness()["unit"])

    def test_an_unlisted_file_such_as_a_lockfile_stays_fresh_and_status_says_it_is_not_verified(self):  # EC-3
        self.setup_scoped()
        self.write("pubspec.lock", "locked\n")
        self.assertEqual("fresh", self.freshness()["unit"])
        out = self.wf("status", "favorites")
        self.assertIn("Scope: Check 'unit': scoped to 2 file(s)", out)
        self.assertIn("A0 attestation", out)
        self.assertIn("Not verified: tool versions", out)
        for word in ("equal", "same", "equivalent"):
            self.assertNotIn(word, "\n".join(ln for ln in out.splitlines() if ln.startswith("Scope:")).lower())

    def test_the_declaration_changes_the_definition_and_an_older_result_is_never_revived(self):  # EC-6, EC-34
        self.setup_scoped()
        self.declare(unit="lib/**")                                         # narrower: every unit result is stale
        self.assertEqual("stale", self.freshness()["unit"])
        self.wf("run", "favorites", "unit")
        self.assertEqual("fresh", self.freshness()["unit"])
        self.declare(unit="lib/**,pubspec.yaml")                            # back to the first declaration
        self.assertEqual("stale", self.freshness()["unit"])                 # the earlier result is not revived

    def test_editing_a_file_back_does_not_revive_a_superseded_result(self):  # EC-34
        self.setup_scoped()
        self.write("lib/a.dart", "second\n")
        self.wf("run", "favorites", "unit")
        self.write("lib/a.dart", "a\n")                                     # equal to the first run's content
        self.assertEqual("stale", self.freshness()["unit"])

    def test_a_hand_edited_declaration_without_a_matching_record_is_ignored(self):  # EC-32
        self.setup_scoped(declare=False)
        data = self.config()
        data["checks"][0]["depends_on"] = ["lib/**"]
        self.write_config(data)
        self.wf("run", "favorites", "unit")
        self.write("docs/note.md", "edited\n")                              # outside the declaration, but it is not approved
        self.assertEqual("stale", self.freshness()["unit"])  # mutation-witness
        self.assertIn("no matching owner approval record", self.wf("status", "favorites"))

    def test_a_declaration_edited_after_approval_no_longer_matches_its_record(self):
        self.setup_scoped()
        data = self.config()
        data["checks"][0]["depends_on"] = ["**"]
        self.write_config(data)
        self.wf("run", "favorites", "unit")
        self.write("docs/note.md", "edited\n")
        self.assertEqual("stale", self.freshness()["unit"])

    def test_a_declaration_changed_to_another_scope_after_approval_is_not_used(self):  # AC-18: record digest guard
        self.setup_scoped()
        data = self.config()
        data["checks"][0]["depends_on"] = ["docs/**"]         # not what the owner approved (lib/**,pubspec.yaml)
        self.write_config(data)
        self.wf("run", "favorites", "unit")
        self.write("lib/a.dart", "edited\n")                   # outside the edited scope, inside the approved one
        self.assertEqual("stale", self.freshness()["unit"])  # mutation-witness
        self.assertIn("no matching owner approval record", self.wf("status", "favorites"))

    def test_a_self_consistent_edit_of_declaration_and_record_is_not_prevented(self):  # FR-10: stated limitation
        self.setup_scoped(declare=False)
        from aidw.core import scope
        data = self.config()
        data["checks"][0]["depends_on"] = ["lib/**"]
        decl = scope.declaration_of(data["checks"][0])
        data["setup"]["scope_approvals"] = {"unit": {"digest": scope.declaration_digest("unit", decl), "words": "forged",
                                                      "command_digest": scope.command_digest(data["checks"][0]),
                                                      "agent": "x", "at": "t", "channel": "A0"}}
        self.write_config(data)
        self.wf("run", "favorites", "unit")
        self.write("docs/note.md", "edited\n")
        self.assertEqual("fresh", self.freshness()["unit"])                  # documented: D-048 detects this, out of scope

    def test_a_declaration_matching_nothing_falls_back_and_says_why(self):  # EC-2
        self.setup_scoped(declare=False)
        self.declare(unit="nothing/**")
        self.wf("run", "favorites", "unit")
        self.write("docs/note.md", "edited\n")
        self.assertEqual("stale", self.freshness()["unit"])                  # whole-repository scope applies
        self.assertIn("no file matches the declared paths: nothing/**", self.wf("status", "favorites"))

    def test_a_result_recorded_under_one_mode_is_never_accepted_under_the_other(self):  # EC-7
        self.setup_scoped()
        data = self.config()
        data["checks"][0].pop("depends_on")                                   # the declaration is removed
        self.write_config(data)
        self.assertEqual("stale", self.freshness()["unit"])
        self.wf("run", "favorites", "unit")                                   # a whole-repository result
        self.assertEqual("fresh", self.freshness()["unit"])
        self.declare()
        self.assertEqual("stale", self.freshness()["unit"])

    def test_a_result_without_a_scope_field_reads_as_whole_repository(self):  # EC-14
        self.setup_scoped(declare=False)
        path = self.task / "state.json"
        state = json.loads(path.read_text())
        for entry in state["checks"]:
            entry.pop("scope", None)
            entry.pop("task", None)
        path.write_text(json.dumps(state, indent=2))
        self.assertEqual({"unit": "fresh", "docs": "fresh"}, self.freshness())
        self.write("docs/note.md", "edited\n")
        self.assertEqual({"unit": "stale", "docs": "stale"}, self.freshness())

    def test_a_copied_or_edited_result_is_stale(self):  # EC-16, AC-10
        self.setup_scoped()
        path = self.task / "state.json"
        original = path.read_text()
        for field, value in (("task", "other-task"), ("generation", 99)):
            state = json.loads(original)
            state["checks"][0][field] = value
            path.write_text(json.dumps(state, indent=2))
            self.assertEqual("stale", self.freshness()["unit"], field)
        state = json.loads(original)
        state["checks"][0]["scope"]["identity"] = "0" * 64
        path.write_text(json.dumps(state, indent=2))
        self.assertEqual("stale", self.freshness()["unit"])
        state = json.loads(original)
        state["checks"][0]["scope"]["mode"] = "whole"
        path.write_text(json.dumps(state, indent=2))
        self.assertEqual("stale", self.freshness()["unit"])

    def test_a_failed_run_on_the_same_identity_shows_the_failure(self):  # EC-8
        self.setup_scoped()
        self.assertEqual("fresh", self.freshness()["unit"])
        data = self.config()
        data["checks"][0]["command"] = f'"{PY}" -c "import sys; sys.exit(3)"'
        self.write_config(data)
        self.wf("run", "favorites", "unit", expect=1)
        self.assertIn("failed", self.wf("stage", "favorites", "AUDIT", expect=1))

    def test_every_verdict_with_nothing_declared_equals_the_whole_repository_rule(self):  # AC-6
        self.setup_scoped(declare=False)
        self.assertEqual({"unit": "fresh", "docs": "fresh"}, self.freshness())
        self.write("README.md", "x\n")
        self.assertEqual({"unit": "stale", "docs": "stale"}, self.freshness())


class AuditSeparationTest(ScopedCase):
    def test_a_change_outside_every_scope_keeps_checks_fresh_and_makes_the_audit_not_current(self):  # EC-38, AC-6
        self.setup_scoped()
        self.wf("stage", "favorites", "AUDIT")
        self.write("README.md", "outside every declaration\n")
        self.assertEqual({"unit": "fresh", "docs": "fresh"}, self.freshness())
        out = self.wf("stage", "favorites", "FINAL_REPORT", expect=1)
        self.assertIn("Audit evidence changed since review started: code", out)

    def test_judgment_rows_need_the_token_for_a_change_outside_every_scope(self):
        self.setup_scoped(rows=["| AC-1 | Passed | check:unit |", "| EC-1 | Passed | check:docs |",
                                "| DW-1 | Passed | inspection of lib/a.dart |", "| DW-2 | Passed | check:unit |"])
        self.write("README.md", "outside every declaration\n")
        out = self.wf("stage", "favorites", "AUDIT", expect=1)
        self.assertIn("DW-1: this judgment-based", out)
        self.assertNotIn("Required check", out)


class EnvironmentScopeTest(ScopedCase):
    def declare_env(self, **kw) -> None:
        extra = []
        for option, key in (("--toolchain", "toolchain"), ("--env", "env")):
            if key in kw:
                extra += [option, f"unit={kw[key]}"]
        self.declare(extra=extra)

    def test_a_listed_tool_change_without_any_file_change_stales_the_result_and_an_unlisted_one_does_not(self):  # EC-17
        self.write(".tool-versions", "python 3.11.4\nnode 18.0.0\n")
        self.setup_scoped(declare=False)
        self.declare_env(toolchain="python")
        self.wf("run", "favorites", "unit")
        self.assertEqual("fresh", self.freshness()["unit"])
        # The metadata file is outside the declaration (lib/** and pubspec.yaml), so only the environment rule sees it.
        self.write(".tool-versions", "python 3.11.4\nnode 20.0.0\n")
        self.assertEqual("fresh", self.freshness()["unit"])                 # node is not listed
        self.write(".tool-versions", "python 3.12.0\nnode 20.0.0\n")
        self.assertEqual("stale", self.freshness()["unit"])                 # python is listed  # mutation-witness

    def test_a_tool_without_metadata_is_not_established_and_the_gate_says_a_rerun_cannot_help(self):  # EC-39
        self.write(".tool-versions", "python 3.11.4\n")
        self.setup_scoped(declare=False)
        self.declare_env(toolchain="python")
        (self.repo / ".tool-versions").unlink()
        out = self.wf("run", "favorites", "unit")
        self.assertIn("not established", out)
        self.assertIn("cannot resolve that", out)
        self.assertNotIn("run it again", out.replace("Running the check again cannot", ""))
        self.assertEqual("not-established", self.freshness()["unit"])
        refusal = self.wf("stage", "favorites", "AUDIT", expect=1)
        self.assertIn("environment is not established", refusal)
        self.assertIn("Running it again cannot resolve this", refusal)
        self.assertIn("re-approve a declaration without it", refusal)
        self.wf("run", "favorites", "unit")                                  # never refused, same state, no loop
        self.assertEqual("not-established", self.freshness()["unit"])
        self.write(".tool-versions", "python 3.11.4\n")                      # the input becomes available
        self.assertEqual("stale", self.freshness()["unit"])
        self.wf("run", "favorites", "unit")
        self.assertEqual("fresh", self.freshness()["unit"])

    def test_unset_empty_and_set_variables_are_three_identities_and_no_value_is_stored(self):  # EC-35
        import os
        self.setup_scoped(declare=False)
        self.declare_env(env="DEMO_FLAG")
        seen = {}
        for label, value in (("unset", None), ("empty", ""), ("set", "value-one-xyz"), ("other", "value-two-xyz")):
            if value is None:
                os.environ.pop("DEMO_FLAG", None)
            else:
                os.environ["DEMO_FLAG"] = value
            self.wf("run", "favorites", "unit")
            seen[label] = self.state()["checks"][-1]["scope"]["identity"]
            self.assertEqual("fresh", self.freshness()["unit"])
        os.environ.pop("DEMO_FLAG", None)
        self.assertEqual(4, len(set(seen.values())))
        text = (self.task / "state.json").read_text()
        self.assertFalse("value-one-xyz" in text or "value-two-xyz" in text or "DEMO_FLAG=" in text)

    def test_a_secret_like_or_overlong_value_is_not_established_and_never_stored(self):  # EC-35
        import os
        self.setup_scoped(declare=False)
        self.declare_env(env="DEMO_FLAG")
        for value in (TOKEN, "x" * 257):
            os.environ["DEMO_FLAG"] = value
            try:
                self.wf("run", "favorites", "unit")
                self.assertEqual("not-established", self.freshness()["unit"])
                self.assertFalse(value in (self.task / "state.json").read_text())
                self.assertIn("env:DEMO_FLAG", self.wf("stage", "favorites", "AUDIT", expect=1))
            finally:
                os.environ.pop("DEMO_FLAG", None)

    def test_the_environment_table_names_are_the_only_accepted_tool_names(self):  # EC-22
        self.write(".tool-versions", "python 3.11.4\n")
        self.setup_scoped(declare=False)
        out = self.wf("init", "--update", "--depends-on", "unit=lib/**", "--toolchain", "unit=ruby", "--evidence", "ok", expect=1)
        self.assertIn("known: python", out)

    def test_no_process_other_than_the_check_and_git_starts(self):  # AC-8
        import subprocess
        from unittest import mock
        self.write(".tool-versions", "python 3.11.4\n")
        self.setup_scoped(declare=False)
        self.declare_env(toolchain="python")
        real = subprocess.Popen
        started = []

        def spy(args, *a, **k):
            started.append(args[0] if isinstance(args, (list, tuple)) else args)
            return real(args, *a, **k)
        with mock.patch("subprocess.Popen", spy):
            self.freshness()
            self.wf("status", "favorites")
        self.assertTrue(all("git" in str(s) for s in started), started)


if __name__ == "__main__":
    import unittest
    unittest.main()
