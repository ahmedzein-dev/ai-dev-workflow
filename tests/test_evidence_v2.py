"""F2.5.1: evidence v2 (environment before execution, output digest, optional redacted log) and the step-attribution
warning (TD-39). Freshness and fingerprints are unchanged."""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
import threading
import unittest
from pathlib import Path
from unittest import mock

from helpers import FilesystemTestCase, FILLED_PLAN, FILLED_SPEC, PY, WorkflowTestCase
from aidw import api
from aidw.core import checks as core_checks
from aidw.core import environment as env
from aidw.core import environment_observe
from aidw.core import gates
from aidw.infra.secrets import find_secrets
from aidw.store import logs
from aidw.store import metadata
from aidw.store import trust as trust_store
from aidw.store.config import load_config

NT = os.name == "nt"
TOKEN = "ghp_" + "a1B2c3D4e5" * 4  # secret-like; never written anywhere


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class EvidenceCase(WorkflowTestCase):
    def _create_fixture_home(self) -> None:
        if not NT:
            return super()._create_fixture_home()
        from aidw.store import windows_logs
        # Temporary paths may use an 8.3 alias. Canonicalize only the synthetic home.
        self.home = self.tmp.resolve(strict=True) / "home"
        windows_logs.create_directory(self.home)
        # Keep the shared app parent private too. Windows Python 3.13 mkdir(0o700)
        # can grant SYSTEM and Administrators rights absent on this user-only fixture.
        with windows_logs.protected_path(self.home, directory=True) as (_, profile):
            windows_logs.create_directory(self.home / ".ai-dev-workflow", profile)

    def to_testing(self, command: str | None = None) -> None:
        if command is None:
            from helpers import use_seed
            use_seed(self, "environment-testing", lambda: self._setup_evidence(command))
        else:
            self._setup_evidence(command)

    def _setup_evidence(self, command):
        check = {"id": "unit", "name": "unit", "command": command or f'"{PY}" -c "print(\'hello\')"', "required": True}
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
        self.write("app.py", "FAVORITES = set()\nprint('hello')\n")
        self.wf("step", "favorites", "S1", "done")
        self.wf("stage", "favorites", "TESTING")

    def last(self) -> dict:
        return self.state()["checks"][-1]

    def log_directory(self) -> Path:
        return self.home / ".ai-dev-workflow" / "logs" / trust_store.project_key(self.repo)


class EnvironmentPureTest(unittest.TestCase):
    def test_declared_constraint_and_unavailable_are_distinct_and_never_observed(self) -> None:
        tools = env.tools_from({
            ".python-version": ("text", "3.11.4\n"),
            "pyproject.toml": ("text", '[project]\nrequires-python = ">=3.9"\n'),
            "package.json": ("text", json.dumps({"engines": {"node": ">=18"}, "packageManager": "pnpm@8.1.0+sha1.abc"})),
            ".nvmrc": ("text", "lts/*"),
            "pubspec.yaml": ("text", "environment:\n  sdk: '>=3.0.0 <4.0.0'\n  flutter: 3.19.0\n"),
            ".tool-versions": ("unavailable", "larger than the read limit"),
        })
        self.assertEqual({"declared": "3.11.4", "source": ".python-version", "basis": "project-configuration"},
                         tools["python"])
        self.assertEqual(">=3.9", tools["python (pyproject.toml)"]["constraint"])
        self.assertEqual("8.1.0", tools["pnpm"]["declared"])
        self.assertEqual(">=3.0.0 <4.0.0", tools["dart"]["constraint"])
        self.assertIn("unavailable", tools["node"])
        self.assertEqual("larger than the read limit", tools[".tool-versions"]["unavailable"])
        for entry in tools.values():
            self.assertEqual("project-configuration", entry["basis"])
            self.assertEqual(1, len([k for k in entry if k in ("declared", "constraint", "unavailable")]))
        text = json.dumps(tools).lower()
        for word in ("observed", "runtime", "actual"):
            self.assertNotIn(word, text)

    def test_secret_like_and_malformed_values_are_never_stored(self) -> None:
        tools = env.tools_from({".python-version": ("text", TOKEN + "\n"), "package.json": ("text", "{not json")})
        self.assertNotIn(TOKEN, json.dumps(tools))
        self.assertIn("unavailable", tools["python"])
        self.assertIn("unavailable", tools["package.json"])

    def test_the_record_holds_no_path_user_or_host_and_marks_when_it_was_captured(self) -> None:
        record = env.environment_record("a" * 40, {})
        self.assertEqual("before-execution", record["captured"])
        self.assertEqual({"captured", "head", "os", "engine_python", "tools"}, set(record))
        self.assertIsNone(env.environment_record("not-a-commit", {})["head"])
        self.assertIsNone(env.environment_record(None, {})["head"])


class MetadataReaderTest(FilesystemTestCase):
    def read(self, name: str):
        return metadata.read_metadata_file(self.repo, name, env.MAX_FILE_BYTES)

    def test_ordinary_files_are_read_and_absent_files_are_absent(self) -> None:
        self.write(".python-version", "3.11.4\n")
        kind, text = self.read(".python-version")
        self.assertEqual(("text", "3.11.4\n"), (kind, text.replace("\r\n", "\n")))  # Windows writes CRLF
        self.assertEqual("absent", self.read(".nvmrc")[0])

    def test_the_limit_is_exact_and_one_byte_more_is_unavailable(self) -> None:
        self.write(".nvmrc", "1" * env.MAX_FILE_BYTES)
        self.assertEqual("text", self.read(".nvmrc")[0])
        self.write(".nvmrc", "1" * (env.MAX_FILE_BYTES + 1))
        self.assertEqual("unavailable", self.read(".nvmrc")[0])

    @unittest.skipIf(NT, "POSIX links")
    def test_a_link_a_directory_and_non_utf8_are_unavailable_and_never_followed(self) -> None:
        outside = self.tmp / "outside.txt"
        outside.write_text("18\n", encoding="utf-8")
        os.symlink(str(outside), str(self.repo / ".nvmrc"))
        (self.repo / ".node-version").mkdir()
        (self.repo / ".python-version").write_bytes(b"\xff\xfe3.11\n")
        for name in (".nvmrc", ".node-version", ".python-version"):
            self.assertEqual("unavailable", self.read(name)[0], name)


class RecordedEvidenceTest(EvidenceCase):
    def test_environment_is_captured_for_a_run_and_is_clean(self) -> None:
        self.write(".python-version", "3.11.4\n")
        self.to_testing()
        self.wf("run", "favorites", "unit")
        entry = self.last()
        head = subprocess.run(["git", "-C", str(self.repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        record = entry["environment"]
        self.assertEqual("before-execution", record["captured"])
        self.assertEqual(head, record["head"])
        self.assertEqual("project-configuration", record["tools"]["python"]["basis"])
        self.assertEqual("3.11.4", record["tools"]["python"]["declared"])
        text = json.dumps(entry)
        for private in (str(self.repo), str(self.tmp), str(self.home)):
            self.assertNotIn(private, text)

    def test_blocked_and_not_applicable_runs_carry_no_new_fields(self) -> None:
        self.to_testing()
        self.wf("run", "favorites", "unit", "--blocked", "no device here")
        entry = self.last()
        for key in ("environment", "output_sha256", "output_bytes", "output_truncated", "log"):
            self.assertNotIn(key, entry)

    def test_a_run_that_could_not_start_carries_no_new_fields(self) -> None:
        self.to_testing()
        with mock.patch.object(api, "execute", return_value=(None, "", 0.0, "the program was not found")):
            self.wf("run", "favorites", "unit", expect=1)
        entry = self.last()
        self.assertEqual("blocked", entry["status"])
        for key in ("environment", "output_sha256", "log"):
            self.assertNotIn(key, entry)

    def test_no_process_other_than_the_check_and_git_is_started(self) -> None:
        self.write(".python-version", "3.11.4\n")
        self.to_testing()
        started = []
        real = subprocess.Popen

        def spy(args, *a, **k):
            started.append(args[0] if isinstance(args, (list, tuple)) else args)
            return real(args, *a, **k)
        with mock.patch("subprocess.Popen", side_effect=spy):
            self.wf("run", "favorites", "unit")
        self.assertTrue(started)
        for program in started:
            self.assertTrue(str(program) == PY or Path(str(program)).name in ("git", "git.exe"), program)

    def test_the_digest_is_the_runners_for_complete_output(self) -> None:
        self.to_testing(f'"{PY}" -c "print(\'hello\')"')
        self.wf("run", "favorites", "unit")
        entry = self.last()
        data = ("hello" + os.linesep).encode()
        self.assertEqual((sha(data), len(data), False),
                         (entry["output_sha256"], entry["output_bytes"], entry["output_truncated"]))

    def test_the_digest_of_empty_output_is_recorded(self) -> None:
        self.to_testing(f'"{PY}" -c "pass"')
        self.wf("run", "favorites", "unit")
        entry = self.last()
        self.assertEqual((sha(b""), 0), (entry["output_sha256"], entry["output_bytes"]))

    def test_truncated_output_keeps_the_runners_digest_and_is_never_recomputed_from_the_excerpt(self) -> None:
        self.to_testing()
        runner = core_checks.ExecutionResult(0, "only the tail", 0.1, None, False, True, 40_000_000, "ab" * 32)
        double = core_checks.ExecuteResultTuple((0, "only the tail", 0.1, None), runner)
        with mock.patch.object(api, "execute", return_value=double):
            self.wf("run", "favorites", "unit")
        entry = self.last()
        self.assertEqual(("ab" * 32, 40_000_000, True),
                         (entry["output_sha256"], entry["output_bytes"], entry["output_truncated"]))
        self.assertNotEqual(sha(b"only the tail"), entry["output_sha256"])

    def test_freshness_and_fingerprints_are_the_same_without_the_new_fields(self) -> None:
        self.to_testing()
        self.wf("run", "favorites", "unit")
        state = self.state()
        cfg = load_config(self.repo)
        with_fields = [(c["id"], f) for c, r, f in gates.check_freshness(self.repo, state, cfg)]
        for entry in state["checks"]:
            for key in ("environment", "output_sha256", "output_bytes", "output_truncated", "log"):
                entry.pop(key, None)
        without = [(c["id"], f) for c, r, f in gates.check_freshness(self.repo, state, cfg)]
        self.assertEqual(with_fields, without)
        self.assertEqual("unit", with_fields[0][0])

    def test_the_environment_is_observed_before_the_process_and_never_re_read(self) -> None:
        self.write(".python-version", "3.10.0\n")
        target = (self.repo / ".python-version").as_posix()
        script = f"open({target!r}, 'w').write('3.12.0')"
        self.to_testing(f'"{PY}" -c "{script}"')
        order, seen = [], []
        real_observe, real_execute = api._observe_environment, api.execute
        api_observe = mock.patch.object(api, "_observe_environment", side_effect=lambda r: (order.append("observe"), seen.append(real_observe(r)), seen[-1])[2])
        api_execute = mock.patch.object(api, "execute", side_effect=lambda *a, **k: (order.append("execute"), real_execute(*a, **k))[1])
        with api_observe, api_execute:
            self.wf("run", "favorites", "unit", expect=None)
        self.assertEqual(["observe", "execute"], order)  # once, before the process, never again
        self.assertEqual("3.12.0", (self.repo / ".python-version").read_text(encoding="utf-8").strip())  # it really ran
        self.assertEqual("3.10.0", seen[0]["tools"]["python"]["declared"])  # the pre-run value, not the rewritten one

    def test_a_process_that_started_but_could_not_be_contained_still_records_the_environment(self) -> None:
        from aidw.infra.process import CONTAINMENT_ERROR
        self.to_testing()
        runner = core_checks.ExecutionResult(None, "", 0.1, CONTAINMENT_ERROR, False, False, 0, "9" * 64)
        double = core_checks.ExecuteResultTuple((None, "", 0.1, CONTAINMENT_ERROR), runner)
        with mock.patch.object(api, "execute", return_value=double):
            self.wf("run", "favorites", "unit", expect=None)
        self.assertIn("environment", self.last())

    def test_an_unreadable_output_never_records_a_made_up_digest(self) -> None:
        from aidw.infra.process import READ_ERROR
        self.to_testing()
        runner = core_checks.ExecutionResult(None, "", 0.1, READ_ERROR, False, False, 0, None)
        double = core_checks.ExecuteResultTuple((None, "", 0.1, READ_ERROR), runner)
        with mock.patch.object(api, "execute", return_value=double):
            self.wf("run", "favorites", "unit", "--keep-log", expect=None)
        entry = self.last()
        self.assertIn("environment", entry)
        for key in ("output_sha256", "output_bytes", "log"):
            self.assertNotIn(key, entry)

    def test_a_secret_like_tool_name_is_never_stored(self) -> None:
        name = "AKIA" + "IOSFODNN7EXAMPLE"
        tools = env.tools_from({".tool-versions": ("text", f"{name} 1.2.3\n")})
        self.assertNotIn(name, json.dumps(tools))
        self.assertIn("unavailable", tools[".tool-versions"])

    def test_loose_text_is_not_a_constraint(self) -> None:
        for value in ("john smith 3", "2024 12 25", "lts/*", "3.x"):
            self.assertEqual("unavailable", env.classify(value)[0], value)
        for value in (">=3.9", "^18.2.0 || ^20", ">=3.0.0 <4.0.0"):
            self.assertEqual("constraint", env.classify(value)[0], value)


class LogTest(EvidenceCase):
    def test_no_log_exists_without_the_option(self) -> None:
        self.to_testing()
        self.wf("run", "favorites", "unit")
        self.assertFalse((self.home / ".ai-dev-workflow" / "logs").exists())
        self.assertNotIn("log", self.last())

    def test_a_kept_log_is_redacted_outside_the_project_private_and_named_without_a_directory(self) -> None:
        self.to_testing(f'"{PY}" -c "print(\'out\', \'ghp_\' + \'a1B2c3D4e5\' * 4)"')
        self.wf("run", "favorites", "unit", "--keep-log")
        entry = self.last()
        log = entry["log"]
        files = [p for p in self.log_directory().iterdir() if p.name.endswith(".log")]
        self.assertEqual([log["file"]], [p.name for p in files])
        self.assertNotIn("/", log["file"])
        self.assertNotIn(os.sep, log["file"])
        data = files[0].read_bytes()
        self.assertNotIn(TOKEN.encode(), data)
        self.assertIn(b"[REDACTED]", data)
        self.assertEqual((sha(data), len(data), True, False), (log["sha256"], log["bytes"], log["redacted"], log["incomplete"]))
        self.assertEqual(entry["output_sha256"], log["original_output_sha256"])
        self.assertNotEqual(log["sha256"], log["original_output_sha256"])  # two digests, two meanings
        self.assertFalse(str(self.log_directory()).startswith(str(self.repo)))
        self.assertNotIn(str(self.home), json.dumps(entry))
        if not NT:
            self.assertEqual(0o600, stat.S_IMODE(files[0].stat().st_mode))
            self.assertEqual(0o700, stat.S_IMODE(self.log_directory().stat().st_mode))

    def test_the_location_does_not_follow_environment_variables(self) -> None:
        self.to_testing()
        other = self.tmp / "other"
        other.mkdir()
        with mock.patch.dict(os.environ, {"HOME": str(other), "USERPROFILE": str(other), "XDG_DATA_HOME": str(other)}):
            self.wf("run", "favorites", "unit", "--keep-log")
        self.assertEqual(1, len(list(self.log_directory().glob("*.log"))))
        self.assertEqual([], list(other.iterdir()))

    def test_a_log_directory_inside_the_project_or_through_a_link_is_refused_and_the_result_is_recorded(self) -> None:
        self.to_testing()
        with mock.patch("aidw.store.trust.account_home", return_value=self.repo):
            with self.assertRaises(logs.LogUnavailable) as caught:
                logs.log_directory(self.repo)
        self.assertNotIn(str(self.repo), str(caught.exception))
        if not NT:
            real = self.tmp / "real-logs"
            real.mkdir()
            base = self.home / ".ai-dev-workflow"
            base.mkdir(exist_ok=True)
            os.symlink(str(real), str(base / "logs"))
            self.wf("run", "favorites", "unit", "--keep-log")
            self.assertIn("unavailable", self.last()["log"])
            self.assertEqual([], list(real.iterdir()))

    @unittest.skipIf(NT, "POSIX modes")
    def test_a_directory_writable_by_others_is_refused(self) -> None:
        self.to_testing()
        directory = self.log_directory()
        directory.mkdir(parents=True)
        directory.chmod(0o777)
        self.wf("run", "favorites", "unit", "--keep-log")
        self.assertIn("unavailable", self.last()["log"])
        self.assertEqual([], list(directory.glob("*.log")))

    def test_bytes_that_fail_the_final_validation_are_never_written(self) -> None:
        self.to_testing()
        with mock.patch.object(logs, "final_bytes", return_value=(("x " + TOKEN).encode(), False)):
            self.wf("run", "favorites", "unit", "--keep-log")
        self.assertIn("unavailable", self.last()["log"])
        self.assertFalse(self.log_directory().exists() and list(self.log_directory().iterdir()))
        with self.assertRaises(logs.LogUnavailable):
            logs.validate_final(("x " + TOKEN).encode())
        with self.assertRaises(logs.LogUnavailable):
            logs.validate_final(b"\xff\xfe")
        with self.assertRaises(logs.LogUnavailable):
            logs.validate_final(b"x" * (logs.MAX_LOG_BYTES + 1))

    def test_a_secret_at_the_truncation_boundary_never_reaches_the_file(self) -> None:
        pad = "x" * (logs.MAX_LOG_BYTES // 2 - 20)
        output = pad + " " + TOKEN + " " + ("y" * 40) + (" z" * logs.MAX_LOG_BYTES) + " " + TOKEN
        data, cut = logs.final_bytes(output)
        self.assertTrue(cut)
        self.assertLessEqual(len(data), logs.MAX_LOG_BYTES)
        logs.validate_final(data)
        self.assertEqual([], find_secrets(data.decode("utf-8")))
        self.assertNotIn("a1B2c3D4e5a1B2", data.decode("utf-8"))

    def test_output_over_the_cap_is_kept_as_head_and_tail_marked_incomplete(self) -> None:
        self.to_testing()
        directory = None
        record = logs.write_log(self.repo, "favorites", "unit", "line\n" * 400_000, False, "c" * 64)
        directory = self.log_directory()
        data = (directory / record["file"]).read_bytes()
        self.assertTrue(record["incomplete"])
        self.assertLessEqual(len(data), logs.MAX_LOG_BYTES)
        self.assertIn(b"log truncated", data)
        self.assertEqual((sha(data), len(data)), (record["sha256"], record["bytes"]))

    def test_a_name_collision_never_overwrites_an_existing_log(self) -> None:
        self.init()
        first = logs.write_log(self.repo, "t", "unit", "first\n", False, "1" * 64)
        existing = self.log_directory() / first["file"]
        with mock.patch.object(logs._random, "token_hex", side_effect=lambda n=4: first["file"].split("-")[-1][:-4]
                               if n == 4 else "ab" * 8), mock.patch.object(logs.time, "strftime", return_value=first["file"].split("-")[-2]):
            with self.assertRaises(logs.LogUnavailable):
                logs.write_log(self.repo, "t", "unit", "second\n", False, "2" * 64)
        self.assertEqual(b"first\n", existing.read_bytes())

    def test_runner_truncated_output_marks_the_log_incomplete(self) -> None:
        self.to_testing()
        record = logs.write_log(self.repo, "favorites", "unit", "short tail", True, "d" * 64)
        self.assertTrue(record["incomplete"])


class RetentionTest(EvidenceCase):
    def make(self, index: int) -> str:
        record = logs.write_log(self.repo, f"t{index}", "unit", f"run {index}\n", False, "e" * 64)
        directory = self.log_directory()
        os.utime(str(directory / record["file"]), (1_700_000_000 + index, 1_700_000_000 + index))
        return record["file"]

    def test_twenty_five_runs_keep_the_newest_twenty_across_tasks_and_spare_foreign_entries(self) -> None:
        self.init()
        directory = self.log_directory()
        if NT:
            self.assertEqual(directory, logs.log_directory(self.repo))
        else:
            directory.mkdir(parents=True, mode=0o700)
        (directory / "notes.txt").write_text("mine", encoding="utf-8")
        (directory / "subdir.log").mkdir()
        names = [self.make(i) for i in range(25)]
        kept = sorted(p.name for p in directory.iterdir() if logs.LOG_NAME.match(p.name) and p.is_file())
        self.assertEqual(sorted(names[5:]), kept)
        self.assertTrue((directory / "notes.txt").exists())
        self.assertTrue((directory / "subdir.log").is_dir())

    @unittest.skipIf(NT, "POSIX links")
    def test_a_link_with_a_log_name_is_never_removed(self) -> None:
        self.init()
        directory = self.log_directory()
        directory.mkdir(parents=True, mode=0o700)
        target = self.tmp / "precious.txt"
        target.write_text("keep", encoding="utf-8")
        link = directory / "old-20200101T000000Z-deadbeef.log"
        os.symlink(str(target), str(link))
        for i in range(25):
            self.make(i)
        self.assertTrue(link.is_symlink())
        self.assertEqual("keep", target.read_text(encoding="utf-8"))

    def test_the_file_just_written_is_never_removed_even_when_it_is_the_oldest(self) -> None:
        self.init()
        for i in range(25):
            self.make(i + 10)
        old = self.make(0)  # an older timestamp than everything kept
        record = logs.write_log(self.repo, "late", "unit", "x", False, "f" * 64)
        directory = self.log_directory()
        os.utime(str(directory / record["file"]), (1, 1))
        logs.apply_retention(directory, record["file"])
        self.assertTrue((directory / record["file"]).exists())
        self.assertNotEqual(old, record["file"])

    def test_a_writer_that_waited_for_the_lock_is_still_counted_newest_and_never_makes_twenty_one(self) -> None:
        self.init()
        for i in range(20):
            self.make(i + 100)
        directory = self.log_directory()
        record = logs.write_log(self.repo, "late", "unit", "x", False, "f" * 64)
        files = [p.name for p in directory.iterdir() if logs.LOG_NAME.match(p.name)]
        self.assertEqual(20, len(files))
        self.assertIn(record["file"], files)

    def test_concurrent_writers_lose_no_log_and_leave_at_most_twenty_complete_files(self) -> None:
        self.init()
        errors = []
        records = []

        def worker(i: int) -> None:
            try:
                records.append(logs.write_log(self.repo, f"t{i % 3}", "unit", f"run {i}\n" * 50, False, "a" * 64))
            except Exception as exc:  # pragma: no cover - the assertion below reports it
                errors.append(exc)
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(25)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual([], errors)
        directory = self.log_directory()
        files = [p for p in directory.iterdir() if logs.LOG_NAME.match(p.name)]
        self.assertLessEqual(len(files), 20)
        by_name = {r["file"]: r for r in records}
        self.assertEqual(25, len(by_name))  # unique names
        for path in files:
            self.assertEqual(by_name[path.name]["sha256"], sha(path.read_bytes()))  # complete, uncorrupted
        self.assertEqual([], [p for p in directory.iterdir() if p.name.startswith(".tmp-")])


class WindowsPermissionTest(EvidenceCase):
    """The mandatory Windows check (fail-closed, never skipped on Windows): the effective rights of the log directory
    and of a written log, principal by principal, are no broader than the profile directory's. A principal that is
    not already allowed on the profile directory, or any extra right, fails the test; an access list that cannot be
    read fails it too. On POSIX the modes are asserted instead."""

    @classmethod
    def rights(cls, path: Path) -> dict:
        out = subprocess.run(["icacls", str(path)], capture_output=True, text=True, check=True).stdout
        return cls.parse(out, str(path))

    @staticmethod
    def parse(out: str, path: str) -> dict:
        found: dict = {}
        for line in out.splitlines():
            line = line.replace(path, "", 1)
            match = re.match(r"^\s*(?P<who>[^:()]+?):(?P<rest>(?:\([^)]*\))+)\s*$", line)
            if not match:
                continue
            who = match.group("who").strip().split("\\")[-1].lower()
            flags = re.findall(r"\(([^)]*)\)", match.group("rest"))
            rights = {r for group in flags for r in group.split(",") if r and r not in ("I", "OI", "CI", "IO", "NP")}
            denied = any(group.startswith("DENY") for group in flags)
            found.setdefault(who, set()).update(rights)
            if denied:
                found[who].add("DENY")
        if not found:
            raise AssertionError("no access-list entries could be read")
        return found

    def test_the_access_list_parser_on_real_icacls_output(self) -> None:
        sample = ("C:\\Users\\me\\.ai-dev-workflow\\logs\\k NT AUTHORITY\\SYSTEM:(I)(OI)(CI)(F)\n"
                  "                                   BUILTIN\\Administrators:(I)(OI)(CI)(F)\n"
                  "                                   PC\\me:(I)(OI)(CI)(F)\n\nSuccessfully processed 1 files; Failed processing 0 files\n")
        found = self.parse(sample, "C:\\Users\\me\\.ai-dev-workflow\\logs\\k")
        self.assertEqual({"system", "administrators", "me"}, set(found))
        self.assertEqual({"F"}, found["me"])
        wide = self.parse(sample + "   Everyone:(R)\n", "x")
        with self.assertRaises(AssertionError):
            self.assert_no_broader(wide, found, "sample")
        with self.assertRaises(AssertionError):
            self.parse("Successfully processed 1 files\n", "x")

    def assert_no_broader(self, actual: dict, allowed: dict, label: str) -> None:
        for who, rights in actual.items():
            if who in ("owner rights", "creator owner"):
                continue  # these name the object's own owner and widen nothing
            self.assertIn(who, allowed, f"{label}: principal {who!r} is not on the profile directory's list")
            self.assertTrue(rights <= allowed[who], f"{label}: {who!r} holds {sorted(rights - allowed[who])} beyond the profile directory")
        for broad in ("everyone", "users", "authenticated users", "guests", "anonymous logon"):
            if broad not in allowed:
                self.assertNotIn(broad, actual, f"{label}: {broad!r} has access")

    def test_effective_permissions_of_the_directory_and_the_file(self) -> None:
        self.init()
        if not NT:
            record = logs.write_log(self.repo, "favorites", "unit", "hello\n", False, "0" * 64)
            directory = self.log_directory()
            self.assertEqual(0o700, stat.S_IMODE(directory.stat().st_mode))
            self.assertEqual(0o600, stat.S_IMODE((directory / record["file"]).stat().st_mode))
            return
        # Windows: use the real account home (the fixture's stand-in home is stopped for this test).
        self._account.stop()
        written = None
        try:
            from aidw.store import windows_logs
            profile = Path(os.path.realpath(str(trust_store.account_home())))
            # Distinguish a profile ACL rejection from a later log-directory failure.
            windows_logs.validate_path(profile, directory=True)
            record = logs.write_log(self.repo, "favorites", "unit", "hello\n", False, "0" * 64)
            directory = logs.log_directory(self.repo)
            path = directory / record["file"]
            written = path
            allowed = self.rights(profile)
            self.assertTrue(str(directory).lower().startswith(str(profile).lower()))
            self.assert_no_broader(self.rights(directory), allowed, "log directory")
            self.assert_no_broader(self.rights(path), allowed, "log file")
            # no ancestor between the profile directory and the log directory is broader either
            for ancestor in (directory.parent, directory.parent.parent):
                self.assert_no_broader(self.rights(ancestor), allowed, "log ancestor " + ancestor.name)
        finally:
            self._account.start()
            if written is not None:
                written.unlink(missing_ok=True)


class StepWarningTest(WorkflowTestCase):
    PLAN = FILLED_PLAN.replace("- **S1:** Add the favorites toggle and list (REQ-1, REQ-2, EC-1).",
                               "- **S1:** Add the favorites toggle and list (REQ-1, REQ-2, EC-1).\n"
                               "- **S2:** Add the favorites list screen (REQ-2).\n- **S3:** Add the tests (EC-1).")

    def to_implementation(self) -> None:
        self.init()
        self.new_task()
        self.to_specification()
        self.write(".ai-dev-workflow/tasks/favorites/spec.md", FILLED_SPEC)
        self.review_spec()
        self.wf("stage", "favorites", "SPEC_APPROVAL")
        self.wf("approve", "favorites", "spec", "--evidence", "Approve spec v1")
        self.write(".ai-dev-workflow/tasks/favorites/plan.md", self.PLAN)
        self.wf("stage", "favorites", "PLAN_APPROVAL")
        self.wf("approve", "favorites", "plan", "--evidence", "Plan approved, go ahead")
        self.wf("preflight", "favorites")

    def test_three_steps_marked_together_warn_for_the_second_and_third_and_change_nothing_else(self) -> None:
        self.to_implementation()
        self.write("app.py", "FAVORITES = set()\n")
        first = self.wf("step", "favorites", "S1", "done")
        self.assertNotIn("Warning", first)
        self.assertIn("1 file(s) attributed", first)
        second = self.wf("step", "favorites", "S2", "done")
        third = self.wf("step", "favorites", "S3", "done")
        for text in (second, third):
            self.assertIn("Warning:", text)
            self.assertIn("0 file(s) attributed", text)
            self.assertIn("never reconstructed", text)
        progress = self.state()["progress"]
        self.assertEqual(["app.py"], progress["S1"]["files"])
        self.assertEqual([], progress["S2"]["files"])
        self.assertEqual([], progress["S3"]["files"])
        self.assertNotIn("warning", json.dumps(self.state()).lower())  # advisory only: nothing is stored

    def test_each_step_marked_after_its_own_work_does_not_warn(self) -> None:
        self.to_implementation()
        for index, step in enumerate(("S1", "S2", "S3")):
            self.write(f"part{index}.py", f"X = {index}\n")
            text = self.wf("step", "favorites", step, "done")
            self.assertNotIn("Warning", text)
            self.assertIn("1 file(s) attributed", text)

    def test_naming_the_files_explicitly_does_not_warn(self) -> None:
        self.to_implementation()
        self.write("app.py", "FAVORITES = set()\n")
        self.wf("step", "favorites", "S1", "done")
        text = self.wf("step", "favorites", "S2", "done", "--files", "app.py")
        self.assertNotIn("Warning", text)
        self.assertIn("1 file(s) attributed", text)


class NestedMetadataTest(EvidenceCase):
    """F2.5.1 audit F-12 (TD-51): metadata that cannot be read never drops the environment object."""

    def pairs(self, text: str):
        return env.tools_from({"package.json": ("text", text)})

    def test_a_document_nested_beyond_the_bound_is_unavailable_with_a_reason(self) -> None:
        deep = "[" * 40 + "]" * 40
        tools = self.pairs('{"engines": {"node": ">=18"}, "x": ' + deep + "}")
        self.assertEqual({"package.json"}, set(tools))
        self.assertIn("nested deeper", tools["package.json"]["unavailable"])

    def test_nesting_inside_a_string_is_not_counted(self) -> None:
        tools = self.pairs('{"engines": {"node": ">=18"}, "x": "' + "[" * 60 + '"}')
        self.assertEqual(">=18", tools["node"]["constraint"])
        self.assertFalse(env.nesting_exceeds('"[[[[[[[[[[[[[[[[[[[["'))
        self.assertTrue(env.nesting_exceeds("[" * 17))
        self.assertFalse(env.nesting_exceeds("[" * 16))

    def test_hostile_and_malformed_documents_are_unavailable_not_exceptions(self) -> None:
        for text in ('{"a": ' + "[" * 100000, "{", '{"engines": 7}', "\x00" * 10, '{"engines": {"node": ' + "9" * 5000 + "}}"):
            tools = self.pairs(text)
            for entry in tools.values():
                self.assertEqual("project-configuration", entry["basis"])

    def test_a_parser_failure_for_one_file_keeps_the_other_files(self) -> None:
        with mock.patch.dict(env._PARSERS, {".nvmrc": lambda t: 1 / 0}):
            tools = env.tools_from({".nvmrc": ("text", "20"), ".python-version": ("text", "3.11.4")})
        self.assertEqual("the file could not be interpreted", tools[".nvmrc"]["unavailable"])
        self.assertEqual("3.11.4", tools["python"]["declared"])

    def test_a_failing_observation_still_stores_the_object_with_a_reason(self) -> None:
        self.to_testing()
        with mock.patch.object(environment_observe, "read_project_metadata", side_effect=RuntimeError("boom")):
            record = api._observe_environment(self.repo)
        self.assertEqual("before-execution", record["captured"])
        self.assertIn("could not be read", record["tools"]["environment"]["unavailable"])
        with mock.patch.object(env, "tools_from", side_effect=RecursionError()):
            self.assertIn("could not be read", api._observe_environment(self.repo)["tools"]["environment"]["unavailable"])
        with mock.patch.object(environment_observe, "git_proc", side_effect=OSError()):
            self.assertIsNone(api._observe_environment(self.repo)["head"])

    def test_a_run_with_a_deeply_nested_package_json_records_the_object(self) -> None:
        self.write("package.json", '{"a": ' + "[" * 200 + "]" * 200 + "}")
        self.to_testing()
        self.wf("run", "favorites", "unit")
        record = self.last()["environment"]
        self.assertIn("nested deeper", record["tools"]["package.json"]["unavailable"])


if __name__ == "__main__":
    unittest.main()
