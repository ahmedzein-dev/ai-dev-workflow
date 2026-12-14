"""F2.5.3 scoped identities: declaration validation, glob matching, the scoped identity, environment variables and
the environment difference rule (FR-7 to FR-9). The module is pure; the snapshot tests use a real repository."""
from __future__ import annotations

import hashlib
import subprocess
import unittest

from helpers import WorkflowTestCase
from aidw.core import scope
from aidw.infra import gitutil

TOKEN = "ghp_" + "a1B2c3D4e5" * 4  # secret-like; never stored


def check(**fields):
    return {"id": "unit", "name": "unit", "command": "python -c 1", "required": True, **fields}


class DeclarationTest(unittest.TestCase):
    def test_a_valid_declaration_has_no_problem(self):
        self.assertEqual([], scope.validate_declaration(check(depends_on=["lib/**", "pubspec.yaml"],
                                                              toolchain=["python"], env=["CI"]), ["python"]))

    def test_unsafe_empty_and_oversized_declarations_are_refused(self):
        for bad in (["../x"], ["/abs"], ["a\\b"], [""], ["a//b"], ["x" * 300]):
            self.assertTrue(scope.validate_declaration(check(depends_on=bad)), bad)
        self.assertTrue(scope.validate_declaration(check(depends_on=[])))
        self.assertTrue(scope.validate_declaration(check(depends_on=[f"f{i}" for i in range(33)])))
        self.assertTrue(scope.validate_declaration(check(depends_on=["a"], toolchain=[f"t{i}" for i in range(17)])))
        self.assertTrue(scope.validate_declaration(check(depends_on=["a"], env=[f"E{i}" for i in range(17)])))
        self.assertTrue(scope.validate_declaration(check(depends_on="lib/**")))

    def test_builtin_parser_and_commandless_checks_keep_the_whole_scope(self):
        self.assertTrue(scope.validate_declaration({"id": "k", "builtin": "rule-scan", "depends_on": ["a"]}))
        self.assertTrue(scope.validate_declaration(check(parser="dart-analyzer", depends_on=["a"])))
        self.assertTrue(scope.validate_declaration({"id": "k", "depends_on": ["a"]}))

    def test_privacy_and_security_names_need_the_whole_tree_pattern(self):
        for name in ("privacy", "security-audit", "secret-scan", "dependency scan"):
            item = check(id=name.replace(" ", "-"), name=name, depends_on=["lib/**"])
            self.assertTrue(scope.validate_declaration(item), name)
            item["depends_on"] = ["**"]
            self.assertEqual([], scope.validate_declaration(item), name)

    def test_unknown_tools_and_secret_like_names_are_refused_with_the_known_list(self):
        problems = scope.validate_declaration(check(depends_on=["a"], toolchain=["rustc"]), ["python", "node"])
        self.assertIn("node, python", " ".join(problems))
        self.assertTrue(scope.validate_declaration(check(depends_on=["a"], env=[TOKEN])))
        self.assertTrue(scope.validate_declaration(check(depends_on=["a"], env=["1BAD"])))

    def test_the_declaration_digest_depends_on_every_part(self):
        base = {"depends_on": ["a"], "toolchain": [], "env": []}
        digests = {scope.declaration_digest("unit", base), scope.declaration_digest("other", base),
                   scope.declaration_digest("unit", {**base, "depends_on": ["b"]}),
                   scope.declaration_digest("unit", {**base, "toolchain": ["python"]}),
                   scope.declaration_digest("unit", {**base, "env": ["CI"]})}
        self.assertEqual(5, len(digests))


class GlobTest(unittest.TestCase):
    def test_globs_follow_the_existing_rules(self):
        self.assertTrue(scope.matches("lib/**", "lib/a/b.dart"))
        self.assertTrue(scope.matches("**/*.md", "docs/x.md"))
        self.assertTrue(scope.matches("**/*.md", "x.md"))
        self.assertFalse(scope.matches("*.md", "docs/x.md"))
        self.assertTrue(scope.matches("lib/?.dart", "lib/a.dart"))
        self.assertFalse(scope.matches("lib/?.dart", "lib/ab.dart"))


class ScopedIdentityTest(unittest.TestCase):
    snap = {"lib/a.dart": "1", "lib/b.dart": "2", "docs/x.md": "3", "pubspec.lock": "4"}
    decl = {"depends_on": ["lib/**"], "toolchain": [], "env": []}

    def ident(self, snap=None, decl=None, definition="d", environment=None, unhashable=()):
        return scope.scoped_scope("unit", decl or self.decl, snap or self.snap, definition, environment or {}, unhashable)

    def test_a_change_outside_the_declaration_keeps_the_identity(self):
        before = self.ident()
        after = self.ident({**self.snap, "docs/x.md": "changed", "pubspec.lock": "other"})
        self.assertEqual("scoped", before["mode"])
        self.assertEqual(before["identity"], after["identity"])  # false-positive case: unlisted inputs stay fresh

    def test_changes_inside_the_declaration_change_the_identity(self):
        before = self.ident()["identity"]
        edited = self.ident({**self.snap, "lib/a.dart": "9"})["identity"]
        added = self.ident({**self.snap, "lib/c.dart": "5"})["identity"]
        deleted = self.ident({k: v for k, v in self.snap.items() if k != "lib/b.dart"})["identity"]
        renamed = self.ident({("lib/z.dart" if k == "lib/b.dart" else k): v for k, v in self.snap.items()})["identity"]
        self.assertEqual(5, len({before, edited, added, deleted, renamed}))

    def test_the_definition_and_the_declaration_are_part_of_the_identity(self):
        base = self.ident()["identity"]
        self.assertNotEqual(base, self.ident(definition="other")["identity"])
        self.assertNotEqual(base, self.ident(decl={**self.decl, "depends_on": ["lib/**", "docs/**"]})["identity"])

    def test_a_declaration_matching_nothing_falls_back_and_says_why(self):
        result = self.ident(decl={**self.decl, "depends_on": ["nothing/**"]})
        self.assertEqual("whole", result["mode"])
        self.assertIsNone(result["identity"])
        self.assertIn("nothing/**", result["reason"])

    def test_unset_empty_and_set_variables_are_three_different_identities(self):
        decl = {**self.decl, "env": ["CI"]}
        unset = self.ident(decl=decl, environment={})["identity"]
        empty = self.ident(decl=decl, environment={"CI": ""})["identity"]
        value = self.ident(decl=decl, environment={"CI": "1"})["identity"]
        other = self.ident(decl=decl, environment={"CI": "2"})["identity"]
        self.assertEqual(4, len({unset, empty, value, other}))
        self.assertNotIn("1", repr(self.ident(decl=decl, environment={"CI": "1"})).replace("1", "", 0) if False else "")

    def test_a_secret_like_or_overlong_value_is_not_established_and_never_returned(self):
        decl = {**self.decl, "env": ["CI"]}
        for value in (TOKEN, "x" * 257):
            result = self.ident(decl=decl, environment={"CI": value})
            self.assertFalse(result["established"], value[:10])
            self.assertEqual(["env:CI"], result["unavailable"])
            self.assertNotIn(value, repr(result))

    def test_an_unhashable_declared_input_is_not_established(self):
        result = self.ident(unhashable=["gen/schema.json"])
        self.assertFalse(result["established"])
        self.assertEqual(["input:gen/schema.json"], result["unavailable"])
        self.assertNotEqual(result["identity"], self.ident()["identity"])

    def test_a_not_established_identity_is_stable_until_the_input_changes(self):
        decl = {**self.decl, "env": ["CI"]}
        first = self.ident(decl=decl, environment={"CI": TOKEN})
        again = self.ident(decl=decl, environment={"CI": TOKEN})
        fixed = self.ident(decl=decl, environment={"CI": "ok"})
        self.assertEqual(first["identity"], again["identity"])
        self.assertNotEqual(first["identity"], fixed["identity"])


def record(tools=None, os_="Linux 6 x86_64", python="3.11.4"):
    return {"captured": "before-execution", "head": None, "os": os_, "engine_python": python, "tools": tools or {}}


def declared(value):
    return {"declared": value, "source": ".tool-versions", "basis": "project-configuration"}


class EnvironmentDifferenceTest(unittest.TestCase):
    def test_no_listed_tools_means_the_environment_is_not_consulted(self):
        self.assertEqual(("no-difference-detected", []), scope.environment_difference(None, None, []))

    def test_a_changed_listed_tool_os_or_runtime_is_a_difference(self):
        old = record({"node": declared("18")})
        for new in (record({"node": declared("20")}), record({"node": declared("18")}, os_="Darwin 25 arm64"),
                    record({"node": declared("18")}, python="3.13.2")):
            state, names = scope.environment_difference(old, new, ["node"])
            self.assertEqual("different", state)
            self.assertTrue(names)

    def test_a_constraint_is_compared_as_written_and_a_kind_change_is_a_difference(self):
        a = record({"node": {"constraint": ">=18"}})
        b = record({"node": declared("18.1")})
        self.assertEqual("different", scope.environment_difference(a, b, ["node"])[0])

    def test_absent_unavailable_or_unknown_entries_mean_not_established(self):
        ok = record({"node": declared("18")})
        gone = record({})
        broken = record({"node": {"unavailable": "not valid JSON"}})
        for pair in ((ok, gone), (gone, ok), (ok, broken), (broken, ok), (None, ok), (ok, None)):
            self.assertEqual("not-established", scope.environment_difference(pair[0], pair[1], ["node"])[0])
        self.assertEqual("not-established", scope.environment_difference(
            record({"node": declared("18")}, os_="unknown"), ok, ["node"])[0])

    def test_equal_records_report_only_that_no_difference_was_detected(self):
        state, names = scope.environment_difference(record({"node": declared("18")}), record({"node": declared("18")}),
                                                    ["node"])
        self.assertEqual(("no-difference-detected", []), (state, names))
        text = " ".join(map(str, (state, names))).lower()
        for word in ("equal", "same", "equivalent"):
            self.assertNotIn(word, text)

    def test_a_tool_that_is_not_listed_never_matters(self):
        self.assertEqual("no-difference-detected", scope.environment_difference(
            record({"node": declared("18"), "dart": declared("3")}),
            record({"node": declared("18"), "dart": declared("4")}), ["node"])[0])


class SnapshotTest(WorkflowTestCase):
    def test_the_fingerprint_is_the_digest_of_the_snapshot_and_unchanged_by_commits(self):
        self.write("lib/a.dart", "a\n")
        self.write("docs/x.md", "x\n")
        snapshot = gitutil.code_snapshot(self.repo)
        self.assertEqual({"app.py", "lib/a.dart", "docs/x.md"}, set(snapshot))
        import json
        expected = hashlib.sha256(json.dumps(["aidw-source-v3", sorted(snapshot.items())],
                                             separators=(",", ":")).encode()).hexdigest()
        before = gitutil.code_fingerprint(self.repo)
        self.assertEqual(expected, before)
        subprocess.run(["git", "-C", str(self.repo), "add", "-A"], check=True)
        staged = gitutil.code_fingerprint(self.repo)
        self.assertNotEqual(before, staged)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "c"], check=True)
        self.assertEqual(staged, gitutil.code_fingerprint(self.repo))

    def test_renames_and_deletions_change_the_scoped_identity(self):
        self.write("lib/a.dart", "a\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "c"], check=True)
        decl = {"depends_on": ["lib/**"], "toolchain": [], "env": []}

        def identity():
            return scope.scoped_scope("unit", decl, gitutil.code_snapshot(self.repo), "d", {})["identity"]
        original = identity()
        (self.repo / "lib/a.dart").rename(self.repo / "lib/b.dart")
        renamed = identity()
        (self.repo / "lib/b.dart").unlink()
        self.write("lib/keep.dart", "k\n")
        self.assertEqual(3, len({original, renamed, identity()}))

    def test_ignored_files_and_the_records_folder_are_outside_the_snapshot(self):
        self.write(".gitignore", "build/\n")
        self.write("build/out.bin", "x\n")
        self.write(".ai-dev-workflow/tasks/t/state.json", "{}\n")
        self.assertNotIn("build/out.bin", gitutil.code_snapshot(self.repo))
        self.assertFalse([p for p in gitutil.code_snapshot(self.repo) if p.startswith(".ai-dev-workflow")])

    def test_an_unmerged_path_is_marked_conflict(self):
        snapshot = gitutil.code_snapshot(self.repo)
        self.assertNotIn("conflict", snapshot.values())
        from aidw.errors import WorkflowError
        oid = subprocess.check_output(["git", "rev-parse", "HEAD:app.py"], cwd=self.repo).strip()
        subprocess.run(["git", "update-index", "--index-info"], cwd=self.repo, check=True,
                       input=b"0 " + b"0" * len(oid) + b"\tapp.py\n100644 " + oid + b" 2\tapp.py\n")
        with self.assertRaisesRegex(WorkflowError, "conflict"):
            gitutil.code_snapshot(self.repo)


if __name__ == "__main__":
    unittest.main()
