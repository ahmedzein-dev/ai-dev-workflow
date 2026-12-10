"""F2.6.2: command identity for the trust store: the Windows tokenizer migration (F-14) and the builtin list (F-6)."""
from __future__ import annotations

import os
import subprocess
import unittest

from helpers import PY, WorkflowTestCase
from aidw.core.command import (command_problem, join_command, legacy_split_command, split_command,
                               windows_interpretation)
from aidw.core import trust as trust_core

ADVERSARIAL = [
    ['a b"c'], ['a\\"b'], ["C:\\dir\\ x\\"], ["", " ", "x"], ['a\\\\"b c'], ['"'], ['\\'], ['\\\\'], ['a"'],
    ['x\\ "y"'], ['tab\there'], ['q"uote d', 'two  spaces', ''], ['ends with backslash\\'], ['\\"'], ['\\\\"'],
    ['plain', 'a b', 'c"d'], ['%PATH% & more'], ["ünï côde"], ['a\\\\\\"b c'],
]


class WindowsRoundTripTest(unittest.TestCase):
    def test_every_adversarial_argument_list_round_trips(self) -> None:
        for args in ADVERSARIAL:
            with self.subTest(args=args):
                text = join_command(args, True)
                self.assertEqual(split_command(text, True), args)
                self.assertEqual(join_command(split_command(text, True), True), text)  # canonical

    def test_the_argument_from_the_finding_round_trips(self) -> None:
        self.assertEqual(split_command(join_command(['a b"c'], True), True), ['a b"c'])

    def test_simple_arguments_are_written_as_before(self) -> None:
        self.assertEqual(join_command(["python", "-m", "unittest"], True), "python -m unittest")
        self.assertEqual(join_command(["a b", ""], True), '"a b" ""')

    def test_posix_join_is_unchanged(self) -> None:
        self.assertEqual(join_command(['a b"c', "x"], False), "'a b\"c' x")


class WindowsMigrationTest(unittest.TestCase):
    def kind(self, text: str) -> str:
        return windows_interpretation(text)[0]

    def test_commands_without_a_backslash_before_a_quote_are_unchanged(self) -> None:
        for text in ('python -m unittest', '"C:\\Program Files\\x.exe" arg', 'a "b c" d', r'C:\dir\x.exe --flag'):
            with self.subTest(text=text):
                self.assertEqual(self.kind(text), "unchanged")
                self.assertEqual(split_command(text, True), legacy_split_command(text))

    def test_a_canonical_command_with_a_changed_meaning_is_reinterpreted_and_shows_both_readings(self) -> None:
        kind, legacy, new = windows_interpretation('"a\\"b c"')
        self.assertEqual(kind, "reinterpreted")
        self.assertEqual(new, ['a"b c'])
        self.assertNotEqual(legacy, new)

    def test_overlapping_legacy_and_canonical_forms_are_distinguished(self) -> None:
        # valid under both rules with different meanings, and canonical under the new rule
        text = join_command(['a" b" c'], True)  # "a\" b\" c": one argument now, three words before
        kind, legacy, new = windows_interpretation(text)
        self.assertEqual(kind, "reinterpreted")
        self.assertIsNotNone(legacy)
        self.assertNotEqual(legacy, new)
        # canonical under the legacy rule only: the new rule reads it differently and it is not canonical
        legacy_text = r'x "C:\dir\\"'
        self.assertEqual(windows_interpretation(legacy_text)[0], "ambiguous")

    def test_a_non_canonical_differing_or_non_tokenizing_command_is_ambiguous_with_a_rewrite_hint(self) -> None:
        for text in (r'x "C:\dir\"', r'a\\"b c" d'):
            with self.subTest(text=text):
                self.assertEqual(self.kind(text), "ambiguous")
                problem = command_problem(text, windows=True)
                self.assertIn("ambiguous", problem)
        self.assertIn("Write it as:", command_problem(r'a\\"b c" d', windows=True))

    def test_the_rewrite_hint_never_contains_a_secret_like_value(self) -> None:
        token = "ghp_" + "a1B2c3D4e5" * 4
        problem = command_problem(f'tool "{token}\\\\" x\\\\"y z" w', windows=True)
        self.assertNotIn(token, problem or "")

    def test_reinterpreted_commands_are_not_refused_by_command_problem_but_flagged_by_identity(self) -> None:
        text = join_command(["python", 'a b"c'], True)
        self.assertIsNone(command_problem(text, windows=True))

    def test_shell_syntax_scan_respects_escaped_quotes_on_windows(self) -> None:
        text = join_command(["python", 'say "hi" & bye'], True)
        self.assertIsNone(command_problem(text, windows=True))
        self.assertIn("shell operator", command_problem('python "a" & b', windows=True) or "")


class WindowsExecutionTest(WorkflowTestCase):
    AUTO_TRUST = False

    @unittest.skipUnless(os.name == "nt", "real Windows argument passing")
    def test_a_generated_canonical_command_runs_with_exact_arguments(self) -> None:
        wanted = ['a b"c', "x\\", "two  spaces", "plain"]
        text = join_command([PY, "-c", "import sys, json; print(json.dumps(sys.argv[1:]))", *wanted], True)
        effective = trust_core.effective_command(self.repo, text, [], windows=True)
        self.assertEqual(list(effective.tokens[3:]), wanted)
        result = subprocess.run(effective.start_args(), capture_output=True, text=True, check=True)
        import json
        self.assertEqual(json.loads(result.stdout), wanted)


class BuiltinListTest(unittest.TestCase):
    def test_export_exit_source_set_and_dot_are_refused_with_the_explicit_shell_remedy(self) -> None:
        for command in ("export FOO=1", "exit 1", "source env.sh", "set -e", ". ./env.sh"):
            with self.subTest(command=command):
                problem = command_problem(command, windows=False)
                self.assertIn("builtin", problem or "")
                self.assertIn("/bin/sh -c", problem)

    def test_they_are_refused_after_a_wrapper_too(self) -> None:
        for command in ("nice export FOO=1", "time exit 1", "env source env.sh"):
            with self.subTest(command=command):
                self.assertIsNotNone(command_problem(command, windows=False))

    def test_ordinary_programs_are_not_affected(self) -> None:
        self.assertIsNone(command_problem("python3 -m unittest", windows=False))
        self.assertIsNone(command_problem("./gradlew test", windows=False))


if __name__ == "__main__":
    unittest.main()
