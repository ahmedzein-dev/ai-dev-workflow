"""Check execution integrity: shell syntax is refused, validation and execution share one tokenizer (TD-32)."""
from __future__ import annotations

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import FILLED_PLAN, FILLED_SPEC, MATRIX_ROWS, PY, WorkflowTestCase
from aidw import api
from aidw.core import gates
from aidw.core.checks import execute
from aidw.core.command import command_problem, failure_kind, join_command, resolve_executable, split_command

NT = os.name == "nt"
# Passes without a shell: Python ignores the extra arguments, exactly like /usr/bin/cd or `true` do.
SHELL_STYLE = f'"{PY}" -c "pass" && echo done'


class CommandSyntaxTest(unittest.TestCase):
    REFUSED = [
        "cd app && flutter test", "a&&b", "a || b", "flutter test>out.txt", "flutter test; flutter analyze",
        "a | b", "a & b", "2>&1", "echo $HOME", 'echo "$(date)"', 'echo "${HOME}"', "echo `date`", "FOO=1 make",
        "cd app", "/usr/bin/cd app", "command -v flutter", "# comment", "echo ok # trailing", "(a)", "a\nb",
        "wait", "read x",
        # an explicit shell does not receive an unquoted operator as shell syntax (audit C1)
        "sh run.sh && flutter test", "bash run.sh && false", "sh -c true && false", "bash -c 'true' || exit 3",
        '"sh" run.sh && false', "sh run.sh > out.txt", "sh -c 'a' ; b",
        # a wrapper starts the same stand-alone builtin
        "env cd x", "nice cd x", "time cd x", "env FOO=1 cd x", "command -v x", "nohup read y",
        "env -u X cd app", "nice -n 5 cd app", "env -C app cd x", "exec -a name cd x", "timeout 5 cd app",
        "sudo cd x", "xargs cd", "env -i cd x",
        # a wrapper option that may consume a value, or a nested wrapper, must not hide a shell or a builtin
        "env -u X sh -c exit 3", "env -u X -u Y sh -c exit 3", "env -S 'sh -c exit' x", "nice -n 5 env -u X cd app",
        "env env sh -c exit 3", "timeout 5 sh -c exit 3", "sudo -u root sh run.sh", "env -- sh -c exit 3",
        "nice -n 5 sh -c exit 3", "env -u X sh run.sh && y", "env -P /bin sh -c exit 3", "stdbuf -o0 cd app", "env",
        # review round: wrapper words with a positional argument, odd durations and assignment names
        "flock f sh -c exit 3", "flock /tmp/l cd app", "chroot /r sh -c exit 3", "taskset 0x1 sh -c exit 3",
        "script out.txt sh -c exit 3", "ionice 3 cd x", "doas sh -c exit", "timeout inf sh -c exit 3",
        "timeout 1e1 cd x", "timeout .5 cd x", "/usr/bin/env sh -c exit 3", "/usr/bin/env cd x", "/usr/bin/timeout 5 cd x",
        "/usr/bin/env -u X sh -c exit 3", "env /usr/bin/env sh -c exit 3", "/usr/bin/flock f cd x", "env 1A=x sh -c exit 3", "env A-B=1 cd x", "builtin cd x", "eval x",
        # an unquoted `-c` script runs only its first word; a quoted `$` outside the script is not expanded
        "sh -c cd app", "bash -lc cd app", "sh -c exit 3", 'bash run.sh --out "$BUILD_DIR/out"',
        'sh run.sh "$(git rev-parse HEAD)"', 'bash run.sh "$HOME"',
    ]
    ACCEPTED = [
        "python3 -c 'print(1 && 2)'", 'grep "a|b" file', "flutter test --filter='x;y'", "true", "diff -r a b",
        "git diff --exit-code", "echo '$HOME'", 'echo "a#b"', "flutter test --name '#1'",
        '/bin/sh -c "cd app && flutter analyze"', "bash -c 'a | b'", "dash -c 'x; y'", "zsh -c 'x > y'",
        'cmd /c "a && b"', 'PowerShell -Command "a; b"', "dart analyze lib", "echo a\\&b",
        'sh -c "echo $HOME"', 'bash -c "echo `date`"', "env FOO=1 python3 -V", "nice python3 -V",
        'bash -lc "cd app && flutter test"', 'bash --login -c "echo $HOME"', 'env bash -c "echo $HOME"',
        "env -i python3 -V", "timeout 5 flutter test", "nice -n 5 flutter test", "sh -c true",
        "sh -c 'echo $0' name",
        "env -u X sh -c 'a && b'", "nice -n 5 env -u X python3 -V", "env -u X -u Y python3 -V",
        "./script --foo", "scripts/watch --poll", "./flock x",
    ]

    def test_shell_syntax_and_builtins_are_refused_without_echoing_the_command(self) -> None:
        for command in self.REFUSED:
            problem = command_problem(command, windows=False)
            self.assertIsNotNone(problem, command)
            self.assertNotIn(command.strip(), problem or "", command)
            self.assertNotIn("flutter", problem or "", command)

    def test_legitimate_quoted_arguments_and_explicit_shells_are_accepted(self) -> None:
        for command in self.ACCEPTED:
            self.assertIsNone(command_problem(command, windows=False), command)

    def test_attached_operators_are_refused_in_both_modes(self) -> None:
        for windows in (False, True):
            for command in ("a&&b", "cmd;", "cmd>out", "a|b", "a<b"):
                self.assertIsNotNone(command_problem(command, windows=windows), (windows, command))

    def test_windows_mode_tokenizes_backslashes_and_quotes_as_execution_does(self) -> None:
        self.assertEqual(["C:\\tools\\flutter.bat", "test"], split_command(r"C:\tools\flutter.bat test", True))
        self.assertEqual(["C:\\Program Files (x86)\\Dart\\bin\\dart.exe", "analyze"],
                         split_command(r'"C:\Program Files (x86)\Dart\bin\dart.exe" analyze', True))
        self.assertEqual(["C:toolsflutter.bat", "test"], split_command(r"C:\tools\flutter.bat test", False))
        self.assertIsNone(command_problem(r"C:\tools\flutter.bat test", windows=True))
        self.assertIsNone(command_problem(r'"C:\Program Files (x86)\Dart\bin\dart.exe" analyze', windows=True))
        self.assertIsNotNone(command_problem('tool "unterminated', windows=True))
        self.assertIsNotNone(command_problem("tool 'x;y'", windows=True))  # a single quote does not quote on Windows

    def test_batch_file_arguments_with_cmd_metacharacters_are_refused(self) -> None:
        for argument in ("a&b", "a|b", "a<b", "a>b", "a^b", "%PATH%", "a!b"):
            problem = command_problem(f'C:\\t\\x.cmd "{argument}"', windows=True)
            self.assertIn("batch file", problem or "", argument)
            self.assertNotIn(argument, problem or "")
        self.assertIsNone(command_problem(r"C:\t\x.cmd safe-arg 1.2", windows=True))
        self.assertIsNotNone(command_problem(r"C:\t\x.bat go", windows=True, extra=["a&b"]))
        self.assertIsNone(command_problem(r"C:\t\x.exe a-b", windows=True))
        self.assertIsNotNone(command_problem(r"cmd /c x.bat a & b", windows=True))  # an explicit shell is scanned too

    def test_a_non_string_command_is_a_problem_not_a_crash(self) -> None:
        for value in (123, ["a", "b"], {"x": 1}, 0, [], False, None):
            self.assertEqual("The command must be a string.", command_problem(value))  # type: ignore[arg-type]
            self.assertEqual("The command must be a string.", gates.definition_problem({"command": value}))

    def test_relative_batch_files_are_resolved_against_the_repository(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            (repo / "tools").mkdir()
            script = repo / "tools" / "run.cmd"  # an extension Windows treats as executable; mode 755 for POSIX
            script.write_text("x", encoding="utf-8")
            script.chmod(0o755)
            self.assertIsNone(resolve_executable("tools/run.cmd"))
            self.assertEqual(os.path.normcase(str(script)),
                             os.path.normcase(resolve_executable("tools/run.cmd", repo) or ""))

    def test_join_command_round_trips(self) -> None:
        for windows in (False, True):
            args = ["tool", "plain", "with space", "x"]
            self.assertEqual(args, split_command(join_command(args, windows), windows))


class FailureKindTest(unittest.TestCase):
    def test_kinds(self) -> None:
        self.assertEqual(("exit-nonzero", None), failure_kind(1, None, "boom"))
        self.assertEqual(("not-executable-or-not-found", None), failure_kind(127, None, ""))
        self.assertEqual(("not-executable-or-not-found", None), failure_kind(126, None, ""))
        self.assertEqual(("signal", None), failure_kind(-15, None, ""))
        self.assertEqual(("timeout", None), failure_kind(None, "it timed out after 5 seconds", ""))
        self.assertEqual(("not-executable-or-not-found", None), failure_kind(None, "'x' was not found on PATH", ""))
        self.assertEqual(("could-not-start", None), failure_kind(None, "it could not start: boom", ""))
        self.assertEqual(("exit-nonzero", "possible-environment-restriction"),
                         failure_kind(1, None, "mkdir: Operation not permitted"))


class ExecuteTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Path(tempfile.mkdtemp(prefix="aidw-exec-"))

    def test_quoted_arguments_reach_the_program_unchanged(self) -> None:
        command = f'"{PY}" -c "import sys; print(sys.argv[1])" "x y"'
        code, output, _, error = execute(self.repo, command, [], 30)
        self.assertEqual((0, None), (code, error))
        self.assertEqual("x y", output.strip())

    def test_missing_program_and_non_executable_file_have_different_messages(self) -> None:
        self.assertIn("was not found on PATH", execute(self.repo, "definitely-not-a-real-command-xyz", [], 5)[3] or "")
        plain = self.repo / "plain.txt"
        plain.write_text("x", encoding="utf-8")
        plain.chmod(stat.S_IRUSR | stat.S_IWUSR)
        message = execute(self.repo, str(plain), [], 5)[3] or ""
        self.assertIn("exists but is not executable" if not NT else "", message)
        self.assertNotIn("was not found on PATH", message if not NT else "")
        self.assertIn("exists but is not executable", execute(self.repo, str(self.repo), [], 5)[3] or "")


class CheckLifecycleTest(WorkflowTestCase):
    """What the owner sees: refusal at configuration and run time, and old results that cannot satisfy a gate."""

    def to_testing(self, checks: list | None = None) -> None:
        self.init(checks=checks)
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

    def set_command(self, command: str) -> None:
        cfg = self.repo / ".ai-dev-workflow/config.json"
        data = json.loads(cfg.read_text(encoding="utf-8"))
        data["checks"][0]["command"] = command
        cfg.write_text(json.dumps(data), encoding="utf-8")

    def write_matrix(self) -> None:
        text = (self.task / "verification.md").read_text(encoding="utf-8")
        text = text.replace("|------|--------|----------|\n", "|------|--------|----------|\n" + MATRIX_ROWS)
        self.write(".ai-dev-workflow/tasks/favorites/verification.md", text)

    def test_init_refuses_a_shell_style_check_and_writes_nothing(self) -> None:
        config = self.tmp / "bad.json"
        config.write_text(json.dumps({"checks": [{"id": "app-test", "command": SHELL_STYLE, "required": True}]}),
                          encoding="utf-8")
        from helpers import EXAMPLE_TEMPLATE
        text = self.wf("init", "--template", str(EXAMPLE_TEMPLATE), "--commit", "all", "--config", str(config), expect=1)
        self.assertIn("shell syntax", text)
        self.assertFalse((self.repo / ".ai-dev-workflow/config.json").exists())

    def test_add_check_refuses_shell_syntax(self) -> None:
        self.init()
        text = self.wf("init", "--update", "--add-check", "bad=cd app && flutter test", expect=1)
        self.assertIn("was not added", text)
        self.assertNotIn("bad", [c["id"] for c in json.loads(
            (self.repo / ".ai-dev-workflow/config.json").read_text(encoding="utf-8"))["checks"]])

    def test_run_refuses_a_shell_style_definition_and_records_nothing(self) -> None:
        self.to_testing()
        self.set_command(SHELL_STYLE)
        text = self.wf("run", "favorites", "unit", expect=1)
        self.assertIn("nothing was recorded", text)
        self.assertEqual([], self.state()["checks"])

    def test_an_ad_hoc_builtin_command_is_refused_too(self) -> None:
        self.to_testing()
        text = self.wf("run", "favorites", "adhoc", "--", "cd", "app", expect=1)
        self.assertIn("nothing was recorded", text)
        self.assertEqual([], self.state()["checks"])

    def test_check_reports_the_invalid_definition(self) -> None:
        self.init()
        self.set_command(SHELL_STYLE)
        text = self.wf("check", expect=1)
        self.assertIn("unit", text)
        self.assertIn("shell syntax", text)

    def test_an_old_passed_result_cannot_satisfy_a_gate_for_an_invalid_definition(self) -> None:
        # The v1.0.3 failure: a shell-style command runs, ignores its arguments and records `passed`.
        patches = [mock.patch.object(api, "command_problem", return_value=None, create=True),
                   mock.patch.object(api, "definition_problem", return_value=None, create=True),
                   mock.patch.object(gates, "definition_problem", return_value=None, create=True)]
        for patch in patches:
            patch.start()
        try:
            self.to_testing([{"id": "unit", "name": "unit check", "command": SHELL_STYLE, "required": True}])
            self.assertIn("passed", self.wf("run", "favorites", "unit"))
            self.write_matrix()
        finally:
            for patch in patches:
                patch.stop()
        self.assertEqual("passed", self.state()["checks"][-1]["status"])
        text = self.wf("stage", "favorites", "AUDIT", expect=1)
        self.assertIn("invalid command definition", text)
        outcome = json.loads(self.wf("outcome", "favorites", "--json"))
        self.assertEqual("Partially Completed", outcome["max"])
        self.assertIn("invalid command definition", " ".join(outcome["reasons"]))
        self.assertEqual("passed", self.state()["checks"][-1]["status"])  # the stored entry is not rewritten

    def test_silent_success_commands_still_pass(self) -> None:
        self.to_testing([{"id": "unit", "name": "unit", "command": f'"{PY}" -c "pass"', "required": True}])
        self.wf("run", "favorites", "unit")
        entry = self.state()["checks"][-1]
        self.assertEqual(("passed", 0), (entry["status"], entry["exit_code"]))
        self.assertNotIn("failure_kind", entry)

    @unittest.skipIf(NT, "needs /bin/sh")
    def test_explicit_shell_runs_as_written_and_failures_are_classified(self) -> None:
        self.to_testing([{"id": "unit", "name": "unit", "command": '/bin/sh -c "cd . && exit 3"', "required": True}])
        self.wf("run", "favorites", "unit", expect=1)
        entry = self.state()["checks"][-1]
        self.assertEqual(("failed", 3, "exit-nonzero"), (entry["status"], entry["exit_code"], entry["failure_kind"]))
        self.set_command('/bin/sh -c "exit 127"')
        self.wf("run", "favorites", "unit", expect=1)
        entry = self.state()["checks"][-1]
        self.assertEqual(("failed", "not-executable-or-not-found"), (entry["status"], entry["failure_kind"]))

    @unittest.skipIf(NT, "POSIX signals")
    def test_signal_termination_is_labelled_without_changing_the_status(self) -> None:
        kill = '"%s" -c "import os, signal; os.kill(os.getpid(), signal.SIGTERM)"' % PY
        self.to_testing([{"id": "unit", "name": "unit", "command": kill, "required": True}])
        self.wf("run", "favorites", "unit", expect=1)
        entry = self.state()["checks"][-1]
        self.assertEqual(("failed", "signal", 15), (entry["status"], entry["failure_kind"], entry["signal"]))
        self.assertIn("[signal]", (self.task / "verification.md").read_text(encoding="utf-8"))

    @unittest.skipIf(NT, "POSIX permissions")
    def test_a_file_without_execute_permission_is_blocked_with_its_own_message(self) -> None:
        self.to_testing([{"id": "unit", "name": "unit", "command": "./plain.sh", "required": True}])
        script = self.repo / "plain.sh"
        script.write_text("echo hi\n", encoding="utf-8")
        script.chmod(0o644)
        self.wf("run", "favorites", "unit", expect=1)
        entry = self.state()["checks"][-1]
        self.assertEqual("blocked", entry["status"])
        self.assertIn("exists but is not executable", entry["reason"])
        self.assertEqual("not-executable-or-not-found", entry["failure_kind"])

    def test_supplemental_commands_keep_their_arguments(self) -> None:
        self.to_testing()
        text = self.wf("run", "favorites", "probe", "--", PY, "-c", "import sys; print(sys.argv[1])", "x y")
        self.assertIn("x y", text)


@unittest.skipUnless(NT, "starts real Windows processes")
class WindowsExecutionTest(unittest.TestCase):
    """Real process starts on a Windows runner: scanner acceptance alone is not proof of Windows execution."""

    def setUp(self) -> None:
        self.base = Path(tempfile.mkdtemp(prefix="aidw-win-"))
        self.tool_dir = self.base / "sp ace"
        self.tool_dir.mkdir()
        (self.tool_dir / "dump.py").write_text(
            "import json, os, sys\nopen(os.path.join(os.path.dirname(__file__), 'out.json'), 'w').write("
            "json.dumps(sys.argv[1:]))\n", encoding="utf-8")
        self.cmd = self.tool_dir / "echoargs.cmd"
        self.cmd.write_text(f'@"{PY}" "%~dp0dump.py" %*\r\n', encoding="utf-8")
        self.plain_dir = self.base / "plain"
        self.plain_dir.mkdir()
        (self.plain_dir / "dump.py").write_text((self.tool_dir / "dump.py").read_text(encoding="utf-8"), encoding="utf-8")
        self.plain = self.plain_dir / "echoargs.cmd"
        self.plain.write_text(f'@"{PY}" "%~dp0dump.py" %*\r\n', encoding="utf-8")

    def args_seen(self, directory: Path) -> list:
        return json.loads((directory / "out.json").read_text(encoding="utf-8"))

    def test_unquoted_path_to_a_batch_file_runs_with_exact_arguments(self) -> None:
        self.assertIsNone(command_problem(f"{self.plain} one two"))
        code, output, _, error = execute(self.base, f"{self.plain} one two", [], 60)
        self.assertEqual((0, None), (code, error), output)
        self.assertEqual(["one", "two"], self.args_seen(self.plain_dir))

    def test_quoted_path_with_a_space_runs_with_exact_arguments(self) -> None:
        command = f'"{self.cmd}" "a b" c'
        self.assertIsNone(command_problem(command))
        code, output, _, error = execute(self.base, command, [], 60)
        self.assertEqual((0, None), (code, error), output)
        self.assertEqual(["a b", "c"], self.args_seen(self.tool_dir))

    def test_unsafe_batch_argument_is_refused_and_nothing_runs(self) -> None:
        for argument in ("a&echo pwned", "a|b", "a^b", "%PATH%"):
            self.assertIn("batch file", command_problem(f'"{self.cmd}" "{argument}"') or "", argument)
        self.assertIn("batch file", command_problem(f'"{self.cmd}" ok', extra=["x&y"]) or "")
        self.assertFalse((self.tool_dir / "out.json").exists())

    def test_explicit_cmd_runs_both_commands(self) -> None:
        code, output, _, error = execute(self.base, 'cmd /c "echo first && echo second"', [], 60)
        self.assertEqual((0, None), (code, error), output)
        self.assertIn("first", output)
        self.assertIn("second", output)

    def test_quoted_exe_path_and_arguments(self) -> None:
        command = f'"{PY}" -c "import sys; print(sys.argv[1])" "x y"'
        self.assertIsNone(command_problem(command))
        code, output, _, error = execute(self.base, command, [], 60)
        self.assertEqual((0, None), (code, error), output)
        self.assertEqual("x y", output.strip())


if __name__ == "__main__":
    unittest.main()
