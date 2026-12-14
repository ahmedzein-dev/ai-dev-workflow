"""F2.6.2: the local trust store, the gate before every check command, the `trust` command, the execution guard and
the account-based store location."""
from __future__ import annotations

import contextlib
import inspect
import io
import json
import os
import re
import stat
import threading
import unittest
from pathlib import Path
from unittest import mock

import workflow
from helpers import FilesystemTestCase, PY, WorkflowTestCase
from aidw import api
from aidw.core import checks as core_checks
from aidw.core.command import join_command
from aidw.core import trust as trust_core
from aidw.store import trust as trust_store

TOKEN = "ghp_" + "a1B2c3D4e5" * 4  # secret-like (GitHub token shape); never printed or stored


def fingerprint(text: str) -> str:
    match = re.search(r"Fingerprint of the pending commands: ([0-9a-f]{16})", text)
    assert match, text
    return match.group(1)


class TrustCase(WorkflowTestCase):
    AUTO_TRUST = False

    def setup_checks(self, accepts_args: bool = False, command: str | None = None) -> None:
        check = {"id": "unit", "name": "unit", "command": command or f'"{PY}" -c "x=1"', "required": True}
        if accepts_args:
            check["accepts_args"] = True
        self.init(checks=[check])
        self.new_task()

    def run_check(self, *args: str, expect: int | None = 0) -> str:
        return self.wf("run", "favorites", *args, expect=expect)

    def review(self, *args: str) -> str:
        return self.wf("trust", *args)

    def confirm(self, *form: str, words: str = "Owner: confirm these commands.", expect: int | None = 0) -> str:
        """Review (options before --), then confirm with the fingerprint it printed."""
        split = form.index("--") if "--" in form else len(form)
        options, rest = list(form[:split]), list(form[split:])
        text = self.review(*options, *rest)
        return self.wf("trust", *options, "--confirm", fingerprint(text), "--evidence", words, *rest, expect=expect)

    def entries(self) -> dict:
        return trust_store.load_entries(self.repo)

    def store_file(self) -> Path:
        return trust_store.store_location(self.repo)


class GateTest(TrustCase):
    def test_unconfirmed_command_does_not_run_and_records_nothing_then_runs_after_confirmation(self) -> None:
        marker = self.tmp / "marker.txt"
        self.setup_checks(command=f'"{PY}" -c "open(r\'{marker}\', \'w\').write(\'x\')"')
        before = (self.task / "state.json").read_bytes()
        text = self.run_check("unit", expect=1)
        self.assertIn("workflow.py trust", text)
        self.assertIn("has not been confirmed", text)
        self.assertFalse(marker.exists())
        self.assertEqual((self.task / "state.json").read_bytes(), before)
        self.confirm()
        self.run_check("unit")
        self.assertTrue(marker.exists())

    def test_review_is_read_only(self) -> None:
        self.setup_checks()
        text = self.review()
        self.assertIn("[new] unit", text)
        self.assertIn("cryptographic proof of human authority".split(" of ")[0], text)
        self.assertFalse(self.store_file().exists())

    def test_a_changed_command_is_unconfirmed_again(self) -> None:
        self.setup_checks()
        self.confirm()
        self.run_check("unit")
        cfg = self.repo / ".ai-dev-workflow" / "config.json"
        data = json.loads(cfg.read_text(encoding="utf-8"))
        data["checks"][0]["command"] = f'"{PY}" -c "x=2"'
        cfg.write_text(json.dumps(data), encoding="utf-8")
        text = self.run_check("unit", expect=1)
        self.assertIn("has changed since it was confirmed", text)

    def test_tokenization_neutral_edit_and_accepts_args_flip_keep_the_identity(self) -> None:
        self.setup_checks()
        self.confirm()
        cfg = self.repo / ".ai-dev-workflow" / "config.json"
        data = json.loads(cfg.read_text(encoding="utf-8"))
        data["checks"][0]["command"] = f'"{PY}"   -c   "x=1"'
        data["checks"][0]["accepts_args"] = True
        cfg.write_text(json.dumps(data), encoding="utf-8")
        self.run_check("unit")

    def test_runtime_arguments_are_part_of_what_is_confirmed(self) -> None:
        self.setup_checks(accepts_args=True, command=f'"{PY}" -c "import sys; print(sys.argv[1:])"')
        self.confirm()
        self.run_check("unit")
        text = self.run_check("unit", "--", "extra", expect=1)
        self.assertIn("trust --check unit -- extra", text)
        self.confirm("--check", "unit", "--", "extra")
        self.run_check("unit", "--", "extra")
        self.run_check("unit", "--", "other", expect=1)

    def test_accepts_args_never_authorizes_an_unconfirmed_command(self) -> None:
        self.setup_checks(accepts_args=True)
        self.confirm()
        self.run_check("unit", "--", "-c", "x=9", expect=1)

    def test_one_confirmation_serves_other_tasks_check_ids_and_supplemental_runs(self) -> None:
        self.setup_checks()
        self.confirm()
        self.run_check("unit")
        self.run_check("unit")
        self.run_check("adhoc", "--", PY, "-c", "x=1")  # the same effective command as a supplemental run
        text = self.run_check("adhoc", "--", PY, "-c", "x=5", expect=1)  # a different command: not confirmed
        self.assertIn("trust --command --", text)
        cfg = self.repo / ".ai-dev-workflow" / "config.json"
        data = json.loads(cfg.read_text(encoding="utf-8"))
        data["checks"].append({"id": "same", "name": "same", "command": f'"{PY}" -c "x=1"', "required": False})
        cfg.write_text(json.dumps(data), encoding="utf-8")
        self.run_check("same")  # same effective command under another id: no new confirmation
        self.assertEqual(len(self.entries()), 1)

    def test_supplemental_command_workflow_end_to_end(self) -> None:
        self.setup_checks()
        text = self.run_check("adhoc", "--", PY, "-c", "x=7", expect=1)
        self.assertIn("workflow.py trust --command --", text)
        review = self.review("--command", "--", PY, "-c", "x=7")
        self.assertIn("[new] supplemental command", review)
        self.assertIn("--confirm", review)
        self.assertLess(review.index("--evidence"), review.rindex(" -- "))  # every option before --
        self.wf("trust", "--command", "--confirm", fingerprint(review), "--evidence", "Owner confirms the ad-hoc run.",
                "--", PY, "-c", "x=7")
        self.run_check("adhoc", "--", PY, "-c", "x=7")
        self.run_check("adhoc", "--", PY, "-c", "x=8", expect=1)

    def test_revoke_removes_the_confirmation(self) -> None:
        self.setup_checks()
        self.confirm()
        self.run_check("unit")
        self.wf("trust", "--revoke", "unit")
        self.run_check("unit", expect=1)
        self.wf("trust", "--revoke", "unit", expect=1)

    def test_built_in_and_recorded_on_purpose_checks_are_not_gated(self) -> None:
        self.setup_checks()
        self.run_check("unit", "--blocked", "cannot run here")
        self.assertFalse(self.store_file().exists())

    def test_there_is_exactly_one_trust_call_in_run_check_and_it_precedes_execute(self) -> None:
        source = inspect.getsource(api.run_check)
        self.assertEqual(source.count("_trust_gate("), 1)
        self.assertLess(source.index("_trust_gate("), source.index("execute("))

    def test_no_environment_variable_or_flag_bypasses_the_gate(self) -> None:
        self.setup_checks()
        env = {name: "1" for name in ("AIDW_TRUST", "AI_DEV_WORKFLOW_TRUST", "AIDW_SKIP_TRUST", "CI", "TRUST_ALL")}
        with mock.patch.dict(os.environ, env):
            self.run_check("unit", expect=1)
            self.run_check("unit", "--force", expect=1)


class ConfirmationTest(TrustCase):
    def test_refusals_write_nothing(self) -> None:
        self.setup_checks()
        fp = fingerprint(self.review())
        self.wf("trust", "--confirm", "0" * 16, "--evidence", "Owner", expect=1)
        self.wf("trust", "--confirm", fp, expect=1)
        self.wf("trust", "--confirm", fp, "--interactive", "--evidence", "Owner", expect=1)
        self.wf("trust", "--confirm", fp, "--evidence", "   ", expect=1)
        self.wf("trust", "--evidence", "Owner", expect=1)
        self.assertFalse(self.store_file().exists())

    def test_a_configuration_change_between_review_and_confirm_is_refused(self) -> None:
        self.setup_checks()
        fp = fingerprint(self.review())
        cfg = self.repo / ".ai-dev-workflow" / "config.json"
        data = json.loads(cfg.read_text(encoding="utf-8"))
        data["checks"][0]["command"] = f'"{PY}" -c "x=3"'
        cfg.write_text(json.dumps(data), encoding="utf-8")
        self.wf("trust", "--confirm", fp, "--evidence", "Owner", expect=1)
        self.assertFalse(self.store_file().exists())

    def test_channels_and_attribution_are_recorded_and_stated(self) -> None:
        self.setup_checks()
        text = self.confirm(words="Owner said: confirm unit")
        self.assertIn("cryptographic proof of human authority".split(" of ")[0], text)
        entry = next(iter(self.entries().values()))
        self.assertEqual(entry["channel"], "A0")
        self.assertIn("confirm unit", entry["evidence"])

    def test_interactive_confirmation_records_a1_after_typing_the_fingerprint(self) -> None:
        self.setup_checks()
        fp = fingerprint(self.review())
        class Terminal(io.StringIO):
            def isatty(self) -> bool:
                return True

        with contextlib.redirect_stdout(Terminal()), mock.patch("sys.stdin.isatty", return_value=True), \
                mock.patch("builtins.input", return_value=fp):
            code = workflow.main(["trust", "--repo", str(self.repo), "--confirm", fp, "--interactive"])
        self.assertEqual(code, 0)
        self.assertEqual(next(iter(self.entries().values()))["channel"], "A1")

    def test_options_after_the_delimiter_are_data_and_confirm_nothing(self) -> None:
        self.setup_checks(accepts_args=True)
        self.wf("trust", "--check", "unit", "--", "--confirm", "0" * 16, "--evidence", "Owner")
        self.wf("trust", "--command", "--", PY, "-c", "x=1", "--confirm", "0" * 16, "--evidence", "Owner")
        self.assertFalse(self.store_file().exists())
        self.wf("trust", "--check", "unit", "x", expect=1)  # arguments need the delimiter

    def test_secret_like_arguments_never_appear_in_guidance_review_errors_or_the_store(self) -> None:
        self.setup_checks(accepts_args=True)
        self.confirm()
        refusal = self.run_check("unit", "--", TOKEN, expect=1)
        self.assertNotIn(TOKEN, refusal)
        self.assertIn(trust_core.ARGS_PLACEHOLDER, refusal)
        review = self.review("--check", "unit", "--", TOKEN)
        self.assertNotIn(TOKEN, review)
        supplemental = self.run_check("adhoc", "--", PY, "-c", "x=1", TOKEN, expect=1)
        self.assertNotIn(TOKEN, supplemental)
        self.wf("trust", "--check", "unit", "--confirm", fingerprint(review), "--evidence", "Owner", "--", TOKEN)
        self.assertNotIn(TOKEN, self.store_file().read_text(encoding="utf-8"))
        self.assertEqual(self.run_check("unit", "--", "plain", expect=1).count(TOKEN), 0)

    def test_ordinary_arguments_are_printed_quoted_so_pasting_reproduces_them(self) -> None:
        self.setup_checks(accepts_args=True)
        text = self.run_check("unit", "--", "two words", expect=1)
        self.assertIn(join_command(["two words"]), text)

    def test_the_same_identity_is_not_added_twice_and_the_cap_is_enforced(self) -> None:
        self.setup_checks()
        self.confirm()
        self.wf("trust", "--confirm", "0" * 16, "--evidence", "Owner", expect=1)  # nothing is pending any more
        self.assertEqual(len(self.entries()), 1)
        many = {f"{i:064x}": {"channel": "A0", "checks": []} for i in range(trust_store.MAX_ENTRIES)}
        trust_store.update_entries(self.repo, lambda _: many)
        with self.assertRaises(trust_store.TrustStoreError):
            trust_store.update_entries(self.repo, lambda e: {**e, "f" * 64: {"channel": "A0", "checks": []}})


class ReinterpretationTest(TrustCase):
    """The Windows migration rule at the API level (platform neutral): a reinterpreted command needs the owner's
    explicit acceptance, an ambiguous one cannot be confirmed."""

    def reinterpreted(self):
        real = trust_core.effective_command

        def fake(repo, command, extra=(), windows=None):
            effective = real(repo, command, extra, windows)
            return trust_core.EffectiveCommand(effective.tokens, effective.executable, effective.launch,
                                               effective.identity, "reinterpreted", ("old", "reading"))
        return mock.patch.object(trust_core, "effective_command", side_effect=fake)

    def test_a_reinterpreted_command_needs_accept_reinterpretation_and_shows_both_readings(self) -> None:
        self.setup_checks()
        with self.reinterpreted():
            review = self.review()
            self.assertIn("Older reading: old reading", review)
            self.assertIn("--accept-reinterpretation", review)
            fp = fingerprint(review)
            self.wf("trust", "--confirm", fp, "--evidence", "Owner", expect=1)
            self.assertFalse(self.store_file().exists())
            self.wf("trust", "--confirm", fp, "--evidence", "Owner", "--accept-reinterpretation")
        self.assertEqual(len(self.entries()), 1)

    def test_the_fingerprint_covers_both_interpretations(self) -> None:
        self.setup_checks()
        plain = fingerprint(self.review())
        with self.reinterpreted():
            self.assertNotEqual(fingerprint(self.review()), plain)

    def test_an_ambiguous_command_is_never_confirmable(self) -> None:
        self.setup_checks()
        with mock.patch.object(trust_core, "effective_command", side_effect=trust_core.UntrustedCommand("ambiguous")):
            self.assertIn("cannot be confirmed", self.review())
            self.wf("trust", "--confirm", "0" * 16, "--evidence", "Owner", "--accept-reinterpretation", expect=1)
        self.assertFalse(self.store_file().exists())


class ExecutableResolutionTest(FilesystemTestCase):
    def test_a_relative_program_is_resolved_against_the_project_not_the_current_directory(self) -> None:
        if os.name == "nt":
            self.skipTest("POSIX scripts")
        other = self.tmp / "other"
        for base, word in ((self.repo, "REPO"), (other, "OTHER")):
            (base / "tools").mkdir(parents=True)
            script = base / "tools" / "x"
            script.write_text(f"#!/bin/sh\necho {word}\n", encoding="utf-8")
            script.chmod(0o755)
        confirmed = trust_core.effective_command(self.repo, "tools/x", [])
        cwd = os.getcwd()
        os.chdir(other)
        try:
            actual = trust_core.effective_command(self.repo, "tools/x", [])
            self.assertEqual(actual.identity, confirmed.identity)
            self.assertTrue(os.path.isabs(actual.launch))
            self.assertEqual(Path(actual.launch).resolve(), (self.repo / "tools" / "x").resolve())
            result = core_checks.execute_detailed(self.repo, "tools/x", [], 5, expected=confirmed)
        finally:
            os.chdir(cwd)
        self.assertIn("REPO", result.output)
        self.assertNotIn("OTHER", result.output)

    def test_relative_search_path_entries_are_ignored(self) -> None:
        if os.name == "nt":
            self.skipTest("POSIX scripts")
        decoy = self.repo / "bin"
        decoy.mkdir()
        script = decoy / "decoyprog"
        script.write_text("#!/bin/sh\necho X\n", encoding="utf-8")
        script.chmod(0o755)
        cwd = os.getcwd()
        os.chdir(self.repo)
        try:
            with mock.patch.dict(os.environ, {"PATH": "bin:" + os.environ.get("PATH", "")}):
                with self.assertRaises(trust_core.UntrustedCommand):
                    trust_core.effective_command(self.repo, "decoyprog", [])
        finally:
            os.chdir(cwd)


class ReviewFindingsTest(TrustCase):
    def test_arguments_after_the_delimiter_without_check_or_command_are_refused(self) -> None:
        self.setup_checks()
        self.wf("trust", "--confirm", "0" * 16, "--evidence", "Owner", "--", "foo", expect=1)
        self.wf("trust", "--", "foo", expect=1)

    def test_option_words_that_name_a_secret_hide_the_following_value_everywhere(self) -> None:
        self.setup_checks(accepts_args=True)
        value = "hunter2plain"
        refusal = self.run_check("unit", "--", "--password", value, expect=1)
        self.assertNotIn(value, refusal)
        review = self.review("--check", "unit", "--", "--password", value)
        self.assertNotIn(value, review)
        self.wf("trust", "--check", "unit", "--confirm", fingerprint(review), "--evidence", "Owner", "--",
                "--password", value)
        self.assertNotIn(value, self.store_file().read_text(encoding="utf-8"))
        supplemental = self.run_check("adhoc", "--", PY, "-c", "x=1", "--token", value, expect=1)
        self.assertNotIn(value, supplemental)


class LiteralDelimiterTest(TrustCase):
    """A literal `--` among the runtime arguments is data: review, confirmation and execution all keep it."""

    def dump_command(self) -> tuple:
        dump = self.tmp / "dump.py"
        dump.write_text("import json, sys\nopen(sys.argv[0] + '.out', 'w').write(json.dumps(sys.argv[1:]))\n", encoding="utf-8")
        return dump, Path(str(dump) + ".out")

    def test_a_literal_delimiter_as_the_first_runtime_argument_is_confirmed_and_executed_exactly(self) -> None:
        dump, out = self.dump_command()
        self.setup_checks(accepts_args=True, command=f'"{PY}" "{dump}"')
        args = ("--", "--", "x", "--", "y z")
        refusal = self.run_check("unit", *args, expect=1)
        self.assertFalse(out.exists())
        review = self.review("--check", "unit", *args)
        self.assertIn(" -- -- x -- ", review.replace("'", "").replace('"', ""))
        self.wf("trust", "--check", "unit", "--confirm", fingerprint(review), "--evidence", "Owner", *args)
        self.run_check("unit", *args)
        self.assertEqual(["--", "x", "--", "y z"], json.loads(out.read_text(encoding="utf-8")))
        # The same arguments without the literal delimiter are a different effective command: not confirmed.
        out.unlink()
        self.run_check("unit", "--", "x", "--", "y z", expect=1)
        self.assertFalse(out.exists())
        self.assertIn("workflow.py trust", refusal)

    def test_the_effective_identity_distinguishes_a_leading_literal_delimiter(self) -> None:
        self.setup_checks(accepts_args=True)
        a = trust_core.effective_command(self.repo, f'"{PY}" -c "x=1"', ["--", "x"])
        b = trust_core.effective_command(self.repo, f'"{PY}" -c "x=1"', ["x"])
        self.assertNotEqual(a.identity, b.identity)
        self.assertEqual(("--", "x"), tuple(a.tokens[-2:]))

    def test_a_supplemental_command_keeps_a_literal_delimiter_argument(self) -> None:
        dump, out = self.dump_command()
        self.setup_checks()
        form = ("--command", "--", PY, str(dump), "--", "z")
        review = self.review(*form)
        self.wf("trust", "--command", "--confirm", fingerprint(review), "--evidence", "Owner", "--", PY, str(dump), "--", "z")
        self.wf("run", "favorites", "adhoc", "--", PY, str(dump), "--", "z")
        self.assertEqual(["--", "z"], json.loads(out.read_text(encoding="utf-8")))


class CommandIdentityFilesystemTest(FilesystemTestCase):
    def test_the_guard_refuses_when_one_argument_differs_even_with_the_same_program(self) -> None:
        command = f'"{PY}" -c "x=1"'
        confirmed = trust_core.effective_command(self.repo, command, ["one"])
        with mock.patch.object(core_checks, "run_process") as runner:
            result = core_checks.execute_detailed(self.repo, command, ["two"], 5, expected=confirmed)
        runner.assert_not_called()
        self.assertEqual(result.error, "the program changed after it was confirmed")

    def test_the_guard_refuses_when_the_program_resolves_elsewhere(self) -> None:
        if os.name == "nt":
            self.skipTest("symbolic links need privileges on Windows")
        first = self.repo / "tools" / "first.sh"
        second = self.repo / "tools" / "second.sh"
        first.parent.mkdir()
        for path in (first, second):
            path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            path.chmod(0o755)
        link = self.repo / "tools" / "run.sh"
        link.symlink_to(first)
        confirmed = trust_core.effective_command(self.repo, "./tools/run.sh", [])
        link.unlink()
        link.symlink_to(second)
        self.assertNotEqual(trust_core.effective_command(self.repo, "./tools/run.sh", []).identity, confirmed.identity)
        with mock.patch.object(core_checks, "run_process") as runner:
            result = core_checks.execute_detailed(self.repo, "./tools/run.sh", [], 5, expected=confirmed)
        runner.assert_not_called()
        self.assertIn("changed after it was confirmed", result.error)

    def test_the_identity_covers_program_and_every_token(self) -> None:
        a = trust_core.effective_command(self.repo, f'"{PY}" -c "x=1"', [])
        self.assertEqual(a.identity, trust_core.effective_command(self.repo, f'"{PY}"  -c   "x=1"', []).identity)
        self.assertNotEqual(a.identity, trust_core.effective_command(self.repo, f'"{PY}" -c "x=1"', ["x"]).identity)
        self.assertNotEqual(a.identity, trust_core.effective_command(self.repo, f'"{PY}" -c "x=2"', []).identity)


class IdentityTest(TrustCase):
    def test_review_confirm_gate_and_executor_use_the_same_effective_command(self) -> None:
        self.setup_checks(accepts_args=True, command=f'"{PY}" -c "import sys; print(sys.argv[1:])"')
        for form, extra in (((), ()), (("--check", "unit", "--", "a b"), ("a b",))):
            self.confirm(*form)
            effective = trust_core.effective_command(self.repo, f'"{PY}" -c "import sys; print(sys.argv[1:])"', extra)
            self.assertIn(effective.identity, self.entries())
            self.assertEqual(api._trust_gate(self.repo, "unit", f'"{PY}" -c "import sys; print(sys.argv[1:])"',
                                             list(extra)).identity, effective.identity)
            seen = {}
            with mock.patch.object(core_checks, "run_process", side_effect=lambda argv, **kw: seen.update(argv=argv) or
                                   mock.Mock(returncode=0, output="", duration_s=0.0, error=None, timed_out=False,
                                             output_truncated=False, output_bytes=0, output_sha256="",
                                             leftover_terminated=False, cleanup_failed=False)):
                core_checks.execute_detailed(self.repo, f'"{PY}" -c "import sys; print(sys.argv[1:])"', list(extra), 5,
                                             expected=effective)
            self.assertEqual(seen["argv"], effective.start_args())
            self.assertEqual(tuple(seen["argv"][1:]), effective.tokens[1:])

    def test_an_unresolvable_program_is_refused_and_not_confirmable(self) -> None:
        self.setup_checks(command="no-such-program-aidw --flag")
        self.run_check("unit", expect=1)
        self.assertIn("cannot be confirmed", self.review())
        self.wf("trust", "--check", "unit", "--confirm", "0" * 16, "--evidence", "Owner", expect=1)


class ProjectKeyFilesystemTest(WorkflowTestCase):
    def test_a_symbolic_linked_checkout_maps_to_one_key(self) -> None:
        if os.name == "nt":
            self.skipTest("symbolic links need privileges on Windows")
        link = self.tmp / "repo-link"
        link.symlink_to(self.repo)
        self.assertEqual(trust_store.project_key(link), trust_store.project_key(self.repo))


class StoreLocationTest(TrustCase):
    def seeded(self, directory: Path) -> None:
        self.store_file().parent
        target = directory / ".ai-dev-workflow" / "trust"
        target.mkdir(parents=True)
        (target / self.store_file().name).write_bytes(self.store_file().read_bytes())

    def test_environment_variables_do_not_move_the_store(self) -> None:
        self.setup_checks()
        decoy = self.tmp / "decoy"
        decoy.mkdir()
        self.confirm()
        original = self.store_file()
        # a second project key would normally not exist here; seed the decoy with the same file under every variable
        for name in ("HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
                     "AI_DEV_WORKFLOW_HOME"):
            with mock.patch.dict(os.environ, {name: str(decoy)}):
                self.assertEqual(trust_store.store_location(self.repo), original)

    def test_a_prepared_directory_named_by_the_environment_cannot_confirm_anything(self) -> None:
        self.setup_checks()
        decoy = self.tmp / "decoy"
        self.confirm()
        self.seeded(decoy)
        trust_store.update_entries(self.repo, lambda e: {})
        with mock.patch.dict(os.environ, {"HOME": str(decoy), "USERPROFILE": str(decoy),
                                          "AI_DEV_WORKFLOW_HOME": str(decoy / ".ai-dev-workflow")}):
            self.run_check("unit", expect=1)

    def test_an_undeterminable_or_unusable_account_home_makes_every_command_unconfirmed(self) -> None:
        self.setup_checks()
        self.confirm()
        for failure in (trust_store.TrustStoreError("The account's home directory could not be determined."),):
            with mock.patch("aidw.store.trust.account_home", side_effect=failure):
                text = self.run_check("unit", expect=1)
                self.assertIn("home directory", text)
        with mock.patch("aidw.store.trust.account_home", return_value=self.repo):  # inside the project
            self.run_check("unit", expect=1)
        with mock.patch("aidw.store.trust.account_home", return_value=self.repo / "sub"):
            self.run_check("unit", expect=1)

    def test_a_confirmation_file_in_the_repository_confirms_nothing(self) -> None:
        self.setup_checks()
        self.confirm()
        data = self.store_file().read_text(encoding="utf-8")
        folder = self.repo / ".ai-dev-workflow" / "trust"
        folder.mkdir(parents=True)
        (folder / self.store_file().name).write_text(data, encoding="utf-8")
        self.store_file().unlink()
        self.run_check("unit", expect=1)

    def test_a_trust_directory_that_is_a_symbolic_link_is_refused(self) -> None:
        if os.name == "nt":
            self.skipTest("symbolic links need privileges on Windows")
        self.setup_checks()
        self.confirm()
        trust_dir = self.store_file().parent
        moved = self.tmp / "elsewhere"
        trust_dir.rename(moved)
        trust_dir.symlink_to(moved)
        text = self.run_check("unit", expect=1)
        self.assertIn("symbolic link", text)

    def test_a_store_inside_the_project_through_a_link_is_refused(self) -> None:
        if os.name == "nt":
            self.skipTest("symbolic links need privileges on Windows")
        self.setup_checks()
        inside = self.repo / "linked-home"
        inside.mkdir()
        with mock.patch("aidw.store.trust.account_home", return_value=inside):
            self.run_check("unit", expect=1)

    def test_unsafe_permissions_and_ownership_fail_closed(self) -> None:
        if os.name == "nt":
            self.skipTest("POSIX permissions")
        self.setup_checks()
        self.confirm()
        path = self.store_file()
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        path.chmod(0o666)
        text = self.run_check("unit", expect=1)
        self.assertIn("writable by others", text)
        path.chmod(0o600)
        path.parent.chmod(0o777)
        try:
            self.assertIn("writable by others", self.run_check("unit", expect=1))
        finally:
            path.parent.chmod(0o700)

    def test_damaged_stores_fail_closed_and_are_left_unmodified(self) -> None:
        self.setup_checks()
        self.confirm()
        path = self.store_file()
        good = path.read_bytes()
        cases = {
            "corrupt": b"{not json",
            "schema": json.dumps({"schema": 2, "entries": {}}).encode(),
            "entry": json.dumps({"schema": 1, "entries": {"abc": {"channel": "A0"}}}).encode(),
            "oversized": b" " * (trust_store.MAX_BYTES + 10),
            "entries-type": json.dumps({"schema": 1, "entries": []}).encode(),
        }
        for name, content in cases.items():
            path.write_bytes(content)
            path.chmod(0o600)
            before = path.read_bytes()
            text = self.run_check("unit", expect=1)
            self.assertIn("not changed", text.replace("it was not changed", "not changed"), name)
            self.wf("trust", "--revoke", "unit", expect=1)
            self.assertEqual(path.read_bytes(), before, name)
        path.write_bytes(good)

    def test_concurrent_confirmations_lose_no_entry(self) -> None:
        self.setup_checks()
        errors: list = []

        def add(index: int) -> None:
            try:
                trust_store.update_entries(self.repo, lambda e: {**e, f"{index:064x}": {"channel": "A0", "checks": []}})
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=add, args=(i,)) for i in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(self.entries()), 8)
        self.assertEqual([p.name for p in self.store_file().parent.iterdir() if p.name.endswith(".tmp")], [])


class WindowsAccountHomeTest(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows account lookup")
    def test_userprofile_does_not_move_the_account_home(self) -> None:
        real = trust_store.account_home()
        with mock.patch.dict(os.environ, {"USERPROFILE": r"C:\decoy", "HOMEDRIVE": "C:", "HOMEPATH": r"\decoy",
                                          "HOME": r"C:\decoy"}):
            self.assertEqual(trust_store.account_home(), real)

    @unittest.skipIf(os.name == "nt", "POSIX account lookup")
    def test_home_does_not_move_the_account_home(self) -> None:
        real = trust_store.account_home()
        with mock.patch.dict(os.environ, {"HOME": "/nonexistent-decoy", "XDG_CONFIG_HOME": "/nonexistent-decoy"}):
            self.assertEqual(trust_store.account_home(), real)

    def test_a_failing_lookup_is_reported_as_a_trust_store_error(self) -> None:
        with mock.patch("pwd.getpwuid", side_effect=KeyError("gone")) if os.name != "nt" else \
                mock.patch("aidw.store.trust._windows_profile_directory", side_effect=OSError("gone")):
            with self.assertRaises(trust_store.TrustStoreError):
                trust_store.account_home()


if __name__ == "__main__":
    unittest.main()
