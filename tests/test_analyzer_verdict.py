"""Analyzer verdicts: recognized, complete output whose exit code its diagnostics explain (TD-33)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import FILLED_PLAN, FILLED_SPEC, PY, WorkflowTestCase
from aidw import api
from aidw.core.checks import analyzer_verdict, parse_analyzer

FIXTURES = Path(__file__).parent / "fixtures" / "analyzer"
MANIFEST = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))["files"]


def load(name: str) -> tuple:
    text = (FIXTURES / name).read_text(encoding="utf-8")
    body, _, last = text.rstrip("\n").rpartition("\nexit=")
    return body, int(last), MANIFEST[name]["command"]


FAIL_ON = ["error", "warning"]
INFO_ONLY_DART = load("dart-info.txt")[0]
INFO_ONLY_FLUTTER = load("flutter-info.txt")[0]


class RealSdkOutputTest(unittest.TestCase):
    """Outputs captured from Dart 3.14.0 and Flutter 3.50.0 with the exit codes they returned."""

    ACCEPTED = {  # file -> (tool, errors, warnings, infos)
        "dart-clean.txt": ("none", 0, 0, 0), "dart-info.txt": ("dart", 0, 0, 1),
        "dart-info-fatal-infos.txt": ("dart", 0, 0, 1), "dart-warn.txt": ("dart", 0, 1, 0),
        "dart-warn-no-fatal-warnings.txt": ("dart", 0, 1, 0), "dart-err.txt": ("dart", 1, 0, 0),
        "dart-mixed.txt": ("dart", 1, 1, 1), "dart-spaced-relative.txt": ("dart", 0, 1, 0),
        "dart-iw-default.txt": ("dart", 0, 1, 1), "dart-iw-nfw.txt": ("dart", 0, 1, 1),
        "dart-iw-nfw-fi.txt": ("dart", 0, 1, 1), "dart-w-nfw-fi.txt": ("dart", 0, 1, 0),
        "flutter-clean.txt": ("flutter", 0, 0, 0), "flutter-info.txt": ("flutter", 0, 0, 1),
        "flutter-info-no-fatal-infos.txt": ("flutter", 0, 0, 1), "flutter-warn.txt": ("flutter", 0, 1, 0),
        "flutter-err.txt": ("flutter", 1, 0, 0), "flutter-mixed.txt": ("flutter", 1, 1, 1),
        "flutter-spaced-absolute.txt": ("flutter", 0, 1, 0), "flutter-iw-nfw.txt": ("flutter", 0, 1, 1),
        "flutter-iw-nfw-nfi.txt": ("flutter", 0, 1, 1), "flutter-w-nfw.txt": ("flutter", 0, 1, 0),
    }
    REFUSED = ["dart-bad-option.txt", "dart-missing-target.txt", "dart-machine.txt", "flutter-bad-option.txt",
               "flutter-missing-target.txt"]

    def test_every_real_run_is_accepted_with_the_right_counts(self) -> None:
        for name, (tool, errors, warnings, infos) in self.ACCEPTED.items():
            output, code, command = load(name)
            verdict = analyzer_verdict(output, code, FAIL_ON, command)
            self.assertTrue(verdict["accepted"], f"{name}: {verdict['reason']}")
            self.assertEqual((errors, warnings, infos),
                             (verdict["counts"]["error"], verdict["counts"]["warning"], verdict["counts"]["info"]), name)
            self.assertEqual(tool, verdict["tool"], name)

    def test_usage_errors_and_unsupported_formats_are_refused(self) -> None:
        for name in self.REFUSED:
            output, code, command = load(name)
            self.assertFalse(analyzer_verdict(output, code, FAIL_ON, command)["accepted"], name)

    def test_dart_output_is_parsed_and_the_old_parser_saw_nothing(self) -> None:
        issues, counts = parse_analyzer(load("dart-warn.txt")[0])
        self.assertEqual(1, counts["warning"])
        self.assertEqual("lib/a.dart", issues[0]["path"])
        self.assertEqual("unused_local_variable", issues[0]["code"])

    def test_spaced_paths_are_kept_whole(self) -> None:
        issues, _ = parse_analyzer(load("flutter-spaced-absolute.txt")[0])
        self.assertTrue(issues[0]["path"].endswith("sp ace/lib/a.dart"), issues[0]["path"])


class VerdictRefusalTest(unittest.TestCase):
    def reason(self, output: str, code: int | None, command: str = "dart analyze") -> str | None:
        verdict = analyzer_verdict(output, code, FAIL_ON, command)
        return None if verdict["accepted"] else verdict["reason"]

    def test_valid_looking_info_output_with_an_unexpected_exit_code_fails(self) -> None:
        for code in (1, 2, 3, 64, 137, 139):
            self.assertIn("exit code", self.reason(INFO_ONLY_DART, code) or "", f"dart exit {code}")
        self.assertIn("exit code 0", self.reason(INFO_ONLY_FLUTTER, 0, "flutter analyze") or "")
        self.assertIsNone(self.reason(INFO_ONLY_DART, 0))
        self.assertIsNone(self.reason(INFO_ONLY_FLUTTER, 1, "flutter analyze"))

    def test_signal_termination_and_missing_exit_codes_never_pass(self) -> None:
        self.assertEqual("run cut short: signal 15", self.reason(INFO_ONLY_DART, -15))
        self.assertEqual("run cut short: signal 9", self.reason(INFO_ONLY_FLUTTER, -9, "flutter analyze"))
        self.assertEqual("run cut short: no exit code", self.reason(INFO_ONLY_DART, None))

    def test_severity_decides_which_exit_code_is_explained(self) -> None:
        warn, err = load("dart-warn.txt")[0], load("dart-err.txt")[0]
        self.assertIn("expected 2", self.reason(warn, 0) or "")
        self.assertIn("expected 3", self.reason(err, 0) or "")
        self.assertIn("expected 3", self.reason(err, 2) or "")
        self.assertIn("expected 1", self.reason(load("flutter-err.txt")[0], 3, "flutter analyze") or "")

    def test_exit_zero_with_nothing_recognizable_fails(self) -> None:
        for output in ("", "Analyzing app...", "garbage\nmore garbage", "BUILD SUCCESSFUL"):
            self.assertEqual("no summary line", self.reason(output, 0), repr(output))

    def test_clean_summary_with_a_failing_exit_code_fails(self) -> None:
        self.assertIn("exit code 3", self.reason("No issues found!", 3) or "")
        self.assertIn("exit code 1", self.reason("No issues found! (ran in 1.0s)", 1, "flutter analyze") or "")

    def test_counts_without_matching_diagnostics_fail(self) -> None:
        self.assertEqual("3 issues reported but 0 parsed", self.reason("3 issues found.", 3))
        self.assertEqual("2 issues reported but 1 parsed",
                         self.reason(INFO_ONLY_DART.replace("1 issue found.", "2 issues found."), 0))

    def test_contradictory_markers_fail(self) -> None:
        self.assertEqual("contradictory summary", self.reason(INFO_ONLY_DART + "\nNo issues found!", 0))
        mixed = INFO_ONLY_DART + "\n" + load("flutter-info.txt")[0].splitlines()[-3]
        self.assertEqual("contradictory summary", self.reason(mixed, 0))

    def test_ambiguous_options_fail(self) -> None:
        self.assertEqual("ambiguous analyzer options",
                         self.reason(INFO_ONLY_DART, 0, "dart analyze --fatal-infos --no-fatal-infos"))

    def test_options_change_the_expected_exit_code(self) -> None:
        self.assertIsNone(self.reason(INFO_ONLY_DART, 1, "dart analyze --fatal-infos"))
        self.assertIsNone(self.reason(INFO_ONLY_FLUTTER, 0, "flutter analyze --no-fatal-infos"))
        warn = load("dart-warn.txt")[0]
        self.assertIsNone(self.reason(warn, 0, "dart analyze --no-fatal-warnings"))
        self.assertIn("expected 0", self.reason(warn, 2, "dart analyze --no-fatal-warnings") or "")


class HostileOutputTest(unittest.TestCase):
    def test_very_long_lines_are_skipped_quickly_and_fail_closed(self) -> None:
        import time
        for line in ("  error • " + " • x" * 20000, "error • a • " + "a:1:2 • " * 20000 + "!"):
            started = time.time()
            verdict = analyzer_verdict(line + "\n1 issue found.\n", 1, ["error", "warning"],
                                       "flutter analyze")
            self.assertLess(time.time() - started, 1.0)
            self.assertFalse(verdict["accepted"])
            self.assertIn("cannot be parsed", verdict["reason"])
        long_error = "  error • " + "x" * 3000 + " • lib/a.dart:1:1 • some_error"
        contradictory = analyzer_verdict(long_error + "\nNo issues found!\n", 0, ["error", "warning"], "flutter analyze")
        self.assertFalse(contradictory["accepted"])

    def test_extra_arguments_are_part_of_the_command_the_options_are_read_from(self) -> None:
        text = "Analyzing probe...\n\n  info - lib/a.dart:1:1 - msg - some_lint\n\n1 issue found.\n"
        self.assertTrue(analyzer_verdict(text, 0, ["error", "warning"], "dart analyze --no-fatal-infos")["accepted"])


class AnalyzerRunTest(WorkflowTestCase):
    """Through run_check, with the analyzer output supplied by the real fixtures."""

    def to_testing(self, fail_on: list | None = None) -> None:
        check = {"id": "analyze", "command": f'"{PY}" -c "print(1)"', "parser": "dart-analyzer", "required": True}
        if fail_on:
            check["fail_on"] = fail_on
        self.init(checks=[check])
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

    def run_with(self, output: str, code: int | None, *args: str, expect: int | None = 0) -> str:
        with mock.patch.object(api, "execute", return_value=(code, output, 0, None)):
            return self.wf("run", "favorites", "analyze", *args, expect=expect)

    def last(self) -> dict:
        return self.state()["checks"][-1]

    def test_real_dart_output_is_counted(self) -> None:
        self.to_testing()
        self.run_with(INFO_ONLY_DART, 0)
        self.assertEqual("passed", self.last()["status"])
        self.assertEqual(1, self.last()["counts"]["info"])

    def test_info_output_with_an_unexpected_exit_code_fails_and_refuses_a_baseline(self) -> None:
        self.to_testing()
        self.run_with(INFO_ONLY_DART, 3, expect=1)
        self.assertEqual("failed", self.last()["status"])
        self.assertIn("exit code 3", self.last()["summary"])
        self.assertIn("no baseline", self.run_with(INFO_ONLY_DART, 3, "--baseline", expect=1))
        self.assertNotIn("analyzer", self.state()["baseline"])

    def test_signal_termination_fails_with_its_kind_and_refuses_a_baseline(self) -> None:
        self.to_testing()
        self.run_with(INFO_ONLY_DART, -15, expect=1)
        self.assertEqual("failed", self.last()["status"])
        self.assertEqual("signal", self.last()["failure_kind"])
        self.assertEqual(15, self.last()["signal"])
        self.assertIn("no baseline", self.run_with(INFO_ONLY_DART, -9, "--baseline", expect=1))
        self.assertNotIn("analyzer", self.state()["baseline"])

    def test_empty_output_with_exit_zero_fails(self) -> None:
        self.to_testing()
        self.run_with("", 0, expect=1)
        self.assertEqual("failed", self.last()["status"])
        self.assertIn("no summary line", self.last()["summary"])

    def test_severity_policy_still_decides_after_an_accepted_verdict(self) -> None:
        self.to_testing(fail_on=["error", "warning"])
        self.run_with(INFO_ONLY_FLUTTER, 1)  # info is not in fail_on
        self.assertEqual("passed", self.last()["status"])
        self.run_with(load("dart-warn-no-fatal-warnings.txt")[0], 0, expect=1)  # a parsed warning is in fail_on
        self.assertEqual("failed", self.last()["status"])


@unittest.skipUnless(os.environ.get("AIDW_LIVE_ANALYZER") == "1" and shutil.which("dart") and shutil.which("flutter"),
                     "set AIDW_LIVE_ANALYZER=1 with Dart and Flutter installed")
class LiveAnalyzerTest(unittest.TestCase):
    def test_real_tools_are_accepted_in_a_throwaway_project(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "lib").mkdir()
            (root / "pubspec.yaml").write_text("name: probe\nenvironment:\n  sdk: ^3.0.0\n", encoding="utf-8")
            (root / "lib" / "a.dart").write_text("void main() { var unused = 1; }\n", encoding="utf-8")
            subprocess.run(["dart", "--suppress-analytics", "pub", "get"], cwd=root, capture_output=True, check=False)
            for command in (["dart", "--suppress-analytics", "analyze"], ["flutter", "analyze"]):
                run = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
                verdict = analyzer_verdict(run.stdout + run.stderr, run.returncode, FAIL_ON, " ".join(command))
                self.assertTrue(verdict["accepted"], f"{command}: {verdict['reason']}")


if __name__ == "__main__":
    unittest.main()
