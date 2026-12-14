"""The process runner (F2.5.2, contract C5): containment, timeouts, bounded output, fail-closed results."""
from __future__ import annotations

import hashlib
import os
import signal
import subprocess
import tempfile
import time
import tracemalloc
import unittest
from pathlib import Path
from unittest import mock

from helpers import FILLED_PLAN, FILLED_SPEC, PY, WorkflowTestCase
import test_analyzer_verdict as analyzer_tests
from aidw import api
from aidw.core import checks
from aidw.core.checks import ExecuteResultTuple, ExecutionResult, execute, execute_detailed
from aidw.infra import process
from aidw.infra.process import (CLEANUP_ERROR, CONTAINMENT_ERROR, READ_ERROR, TEMP_ERROR, ContainmentError,
                                run_process)

NT = os.name == "nt"
MIB = 1024 * 1024
POSIX_ONLY = unittest.skipIf(NT, "POSIX signals and process groups")
SPAWN_SLEEPER = (
    "import subprocess, sys, pathlib\n"
    "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
    "pathlib.Path(sys.argv[1]).write_text(str(p.pid))\n"
)


def pid_alive(pid: int) -> bool:
    if NT:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def wait_gone(pid: int, seconds: float = 3.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if not pid_alive(pid):
            return True
        time.sleep(0.05)
    return not pid_alive(pid)


class RunnerTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cwd = self.tmp.name

    def run_py(self, code: str, *args: str, **kw):  # type: ignore[no-untyped-def]
        kw.setdefault("timeout", 20)
        return run_process([PY, "-c", code, *args], cwd=self.cwd, **kw)

    def pid_file(self) -> str:
        return str(Path(self.cwd) / "child.pid")

    def read_pid(self, seconds: float = 10.0) -> int:
        end = time.monotonic() + seconds
        while True:
            try:
                return int(Path(self.pid_file()).read_text())
            except (FileNotFoundError, ValueError):  # not written yet, or written only in part
                if time.monotonic() > end:
                    raise
                time.sleep(0.05)


class ValidationTest(RunnerTestCase):
    def test_invalid_parameters_raise_before_anything_starts(self) -> None:
        bad = [
            dict(argv="python"), dict(argv=[]), dict(argv=[""]), dict(argv=[1]), dict(argv=[PY, 1]),
            dict(cwd=os.path.join(self.cwd, "missing")), dict(env={"A": 1}), dict(env=["A=1"]),
            dict(timeout=0), dict(timeout=-1), dict(timeout=True), dict(timeout=float("nan")),
            dict(timeout=float("inf")), dict(timeout=process.MAX_TIMEOUT_S + 1),
            dict(max_output_bytes=4095), dict(max_output_bytes=(1 << 30) + 1), dict(max_output_bytes=True),
            dict(max_output_bytes=4096.0), dict(kill_grace_s=-0.1), dict(kill_grace_s=301), dict(kill_grace_s=True),
            dict(input_text=b"x"), dict(input_text="x" * (MIB + 1)),
        ]
        for override in bad:
            params = dict(argv=[PY, "-c", "pass"], cwd=self.cwd, env=None, timeout=5, input_text=None,
                          max_output_bytes=4096, kill_grace_s=1)
            params.update(override)
            argv = params.pop("argv")
            with self.subTest(override=override), mock.patch.object(subprocess, "Popen") as popen:
                with self.assertRaises(ValueError):
                    run_process(argv, **params)
                popen.assert_not_called()

    def test_boundary_values_are_accepted(self) -> None:
        for kw in (dict(max_output_bytes=4096), dict(max_output_bytes=1 << 30), dict(kill_grace_s=0),
                   dict(kill_grace_s=300), dict(timeout=process.MAX_TIMEOUT_S), dict(timeout=0.5),
                   dict(input_text="x" * MIB)):
            with self.subTest(kw=kw):
                result = self.run_py("pass", **kw)
                self.assertIsNone(result.error)
                self.assertEqual(0, result.returncode)

    def test_messages_never_contain_argv_env_or_input_values(self) -> None:
        probe = "marker-value-123"
        for call in (lambda: run_process([PY, probe], cwd=self.cwd, env={"K": 1}, timeout=5),  # type: ignore[dict-item]
                     lambda: run_process([PY, probe], cwd=self.cwd, timeout=5, input_text=b"x")):  # type: ignore[arg-type]
            with self.assertRaises(ValueError) as caught:
                call()
            self.assertNotIn(probe, str(caught.exception))
        result = run_process([os.path.join(self.cwd, "no-such-program"), "--token=" + probe], cwd=self.cwd,
                             env={"K": probe}, timeout=5)
        self.assertIsNotNone(result.error)
        self.assertNotIn(probe, result.error or "")
        self.assertIsNone(result.returncode)

    def test_module_imports_nothing_from_the_engine_layers_and_reads_no_keys(self) -> None:
        source = Path(process.__file__).read_text(encoding="utf-8")
        for forbidden in ("aidw.core", "aidw.store", "aidw.api", "from aidw import"):
            self.assertNotIn(forbidden, source)
        for word in ("ssh-keygen", "gpg", "id_rsa", "keyring", "getpass", "os.environ"):
            self.assertNotIn(word, source.lower())


class OutputTest(RunnerTestCase):
    def test_result_fields_for_a_normal_exit(self) -> None:
        result = self.run_py("import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)")
        self.assertEqual(3, result.returncode)
        self.assertIsNone(result.signal)
        self.assertFalse(result.timed_out or result.leftover_terminated or result.cleanup_failed)
        self.assertIsNone(result.error)
        self.assertEqual("out\nerr\n", result.output.replace("\r\n", "\n"))
        if os.linesep == "\n":
            self.assertEqual(hashlib.sha256(b"out\nerr\n").hexdigest(), result.output_sha256)
        self.assertEqual(hashlib.sha256(b"").hexdigest(), self.run_py("pass").output_sha256)

    def test_megabytes_on_both_streams_do_not_block_and_the_digest_is_correct(self) -> None:
        code = ("import sys; sys.stdout.buffer.write(b'x' * 1048576); sys.stdout.flush(); "
                "sys.stderr.buffer.write(b'y' * 1048576)")
        started = time.monotonic()
        result = self.run_py(code, timeout=15)
        self.assertLess(time.monotonic() - started, 15)
        self.assertFalse(result.timed_out)
        self.assertEqual(2 * MIB, result.output_bytes)
        self.assertEqual(hashlib.sha256(b"x" * MIB + b"y" * MIB).hexdigest(), result.output_sha256)
        self.assertFalse(result.output_truncated)
        self.assertEqual("x" * MIB + "y" * MIB, result.output)

    def test_truncation_keeps_exactly_the_cap_with_the_specified_head(self) -> None:
        for cap in (4096, 100000, 32 * MIB):
            with self.subTest(cap=cap):
                total = cap + 12345
                alphabet = "abcdefghijklmnopqrstuvwxyz"
                result = self.run_py(f"import sys; sys.stdout.write(('{alphabet}' * ({total} // 26 + 1))[:{total}])",
                                     max_output_bytes=cap, timeout=120)
                data = (alphabet * (total // 26 + 1))[:total].encode()
                self.assertTrue(result.output_truncated)
                self.assertEqual(total, result.output_bytes)
                self.assertEqual(hashlib.sha256(data).hexdigest(), result.output_sha256)
                head_len = min(MIB, cap // 4)
                marker_start = result.output.index("\n[... ")
                marker_end = result.output.index("...]\n") + len("...]\n")
                head, tail = result.output[:marker_start], result.output[marker_end:]
                self.assertEqual(head_len, len(head))
                self.assertEqual(cap - head_len, len(tail))
                self.assertEqual(data[:head_len].decode(), head)
                self.assertEqual(data[-(cap - head_len):].decode(), tail)

    def test_truncation_never_splits_a_character_and_the_digest_covers_everything(self) -> None:
        text = "é€😀" * 20000
        result = self.run_py("import sys; sys.stdout.buffer.write(('é€😀' * 20000).encode())",
                             max_output_bytes=4096)
        self.assertTrue(result.output_truncated)
        self.assertNotIn("�", result.output)
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), result.output_sha256)

    def test_invalid_utf8_is_decoded_with_replacement_and_hashed_raw(self) -> None:
        result = self.run_py("import sys; sys.stdout.buffer.write(b'ok \\xff\\xfe')")
        self.assertEqual(hashlib.sha256(b"ok \xff\xfe").hexdigest(), result.output_sha256)
        self.assertTrue(result.output.startswith("ok "))

    def test_the_marker_text_is_not_a_truncation_signal(self) -> None:
        marker = "\\n[... 5 bytes omitted from the retained output ...]\\n"
        result = self.run_py(f"print('{marker}')")
        self.assertFalse(result.output_truncated)
        self.assertIsNone(result.error)

    def test_retained_memory_stays_within_a_stated_multiple_of_the_cap_for_non_ascii_output(self) -> None:
        cap = MIB
        for label, code in (("4-byte", "sys.stdout.buffer.write('😀'.encode() * 4000000)"),
                            ("invalid", "sys.stdout.buffer.write(b'\\xff' * 16000000)")):
            with self.subTest(label=label):
                tracemalloc.start()
                try:
                    result = self.run_py("import sys; " + code, max_output_bytes=cap, timeout=60)
                    _, peak = tracemalloc.get_traced_memory()
                finally:
                    tracemalloc.stop()
                self.assertTrue(result.output_truncated)
                self.assertLess(peak, 10 * cap)  # measured worst case is about 8 times the cap

    def test_retained_memory_is_bounded_by_the_cap_not_the_output(self) -> None:
        tracemalloc.start()
        try:
            result = self.run_py("import sys; sys.stdout.buffer.write(b'z' * (64 * 1048576))", max_output_bytes=MIB,
                                 timeout=60)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertTrue(result.output_truncated)
        self.assertEqual(64 * MIB, result.output_bytes)
        self.assertLess(peak, 8 * MIB)  # measured about 2x the cap for ASCII output

    def test_temporary_files_are_gone_after_every_kind_of_result(self) -> None:
        created = []
        real = process._temp_file

        def tracking() -> object:
            handle = real()
            created.append(handle)
            return handle

        with mock.patch.object(process, "_temp_file", side_effect=tracking):
            self.run_py("print(1)")
            self.run_py("import time; time.sleep(30)", timeout=0.5, kill_grace_s=0.5)
            run_process([os.path.join(self.cwd, "missing-program")], cwd=self.cwd, timeout=5)
        self.assertGreaterEqual(len(created), 6)
        self.assertTrue(all(handle.closed for handle in created))

    def test_a_temporary_file_that_cannot_be_created_starts_nothing(self) -> None:
        with mock.patch.object(process, "_temp_file", side_effect=OSError("disk")), \
                mock.patch.object(subprocess, "Popen") as popen:
            result = self.run_py("print(1)")
        popen.assert_not_called()
        self.assertEqual(TEMP_ERROR, result.error)
        self.assertIsNone(result.returncode)
        self.assertIsNone(result.output_sha256)

    def test_an_unreadable_output_file_is_never_a_complete_looking_result(self) -> None:
        with mock.patch.object(process, "_read_output", side_effect=OSError("io")):
            result = self.run_py("print(1)")
        self.assertEqual(READ_ERROR, result.error)
        self.assertIsNone(result.output_sha256)
        self.assertEqual("", result.output)


class InputTest(RunnerTestCase):
    def test_standard_input_is_closed_by_default(self) -> None:
        started = time.monotonic()
        result = self.run_py("import sys; print(repr(sys.stdin.read()))", timeout=10)
        self.assertLess(time.monotonic() - started, 10)
        self.assertEqual("''", result.output.strip())

    def test_input_text_is_delivered_exactly(self) -> None:
        text = "line one\nünïcode €\n"
        result = self.run_py("import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())", input_text=text)
        self.assertEqual(text, result.output.replace("\r\n", "\n"))

    def test_large_input_that_is_never_read_does_not_bypass_the_timeout(self) -> None:
        started = time.monotonic()
        result = self.run_py("import time; time.sleep(60)", input_text="x" * MIB, timeout=1, kill_grace_s=1)
        self.assertTrue(result.timed_out)
        self.assertLess(time.monotonic() - started, 8)


class StartFailureTest(RunnerTestCase):
    def test_a_program_that_cannot_start_returns_an_error_and_no_exception(self) -> None:
        result = run_process([os.path.join(self.cwd, "does-not-exist")], cwd=self.cwd, timeout=5)
        self.assertIsNone(result.returncode)
        self.assertTrue((result.error or "").startswith("it could not start"))
        self.assertFalse(result.timed_out)

    @POSIX_ONLY
    def test_a_signal_death_reports_the_signal(self) -> None:
        result = self.run_py("import os, signal; os.kill(os.getpid(), signal.SIGKILL)")
        self.assertEqual(-signal.SIGKILL, result.returncode)
        self.assertEqual(int(signal.SIGKILL), result.signal)


class TimeoutAndContainmentTest(RunnerTestCase):
    def test_a_timeout_stops_the_whole_tree(self) -> None:
        code = SPAWN_SLEEPER + "import time; time.sleep(120)"
        result = self.run_py(code, self.pid_file(), timeout=5, kill_grace_s=1)  # ample time for two interpreter starts
        self.assertTrue(result.timed_out)
        self.assertIsNone(result.returncode)
        self.assertEqual("it timed out after 5 seconds", result.error)
        self.assertFalse(result.cleanup_failed)
        self.assertTrue(wait_gone(self.read_pid()), "the grandchild survived the timeout")

    @POSIX_ONLY
    def test_a_program_that_ignores_sigterm_is_killed_after_the_grace_period(self) -> None:
        code = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('ready', flush=True); time.sleep(120)"
        started = time.monotonic()
        result = self.run_py(code, timeout=5, kill_grace_s=1)  # the handler is installed well before 5 seconds
        elapsed = time.monotonic() - started
        self.assertTrue(result.timed_out)
        self.assertGreaterEqual(elapsed, 5.9)
        self.assertLess(elapsed, 5 + 1 + process.CONFIRM_WAIT_S + 3)
        self.assertEqual("ready", result.output.strip())

    def test_a_leftover_background_process_is_terminated_after_a_normal_exit(self) -> None:
        result = self.run_py(SPAWN_SLEEPER, self.pid_file())
        self.assertEqual(0, result.returncode)
        self.assertTrue(result.leftover_terminated)
        self.assertFalse(result.cleanup_failed)
        self.assertIsNone(result.error)
        self.assertTrue(wait_gone(self.read_pid()), "the leftover survived")

    def test_a_clean_run_is_not_marked_as_having_leftovers(self) -> None:
        result = self.run_py("pass")
        self.assertFalse(result.leftover_terminated)
        self.assertIsNotNone(result.output_sha256)

    def test_a_child_started_as_the_first_action_never_survives_50_runs(self) -> None:
        pids = []
        for index in range(50):
            pid_file = Path(self.cwd) / f"child-{index}.pid"
            result = self.run_py(SPAWN_SLEEPER, str(pid_file))
            self.assertTrue(result.leftover_terminated, index)
            self.assertFalse(result.cleanup_failed, index)
            pids.append(int(pid_file.read_text()))
        survivors = [pid for pid in pids if not wait_gone(pid, 3)]
        self.assertEqual([], survivors)

    def wait_for_pid_file(self) -> None:
        self.read_pid()

    def test_interruption_while_waiting_stops_the_tree_and_propagates(self) -> None:
        code = SPAWN_SLEEPER + "import time; time.sleep(120)"
        real_wait = subprocess.Popen.wait
        calls = []

        def interrupted(proc, timeout=None):  # type: ignore[no-untyped-def]
            calls.append(proc)
            if len(calls) <= 2:
                self.wait_for_pid_file()
                raise KeyboardInterrupt
            return real_wait(proc, timeout=timeout)

        with mock.patch.object(subprocess.Popen, "wait", interrupted):
            with self.assertRaises(KeyboardInterrupt):
                self.run_py(code, self.pid_file(), timeout=60)
        self.assertEqual(3, len(calls))
        self.assertIsNotNone(calls[0].returncode, "the interrupted leader was not reaped")
        self.assertTrue(wait_gone(self.read_pid()), "the grandchild survived the interruption")

    @POSIX_ONLY
    def test_interruption_during_the_grace_period_still_kills_a_group_that_ignores_sigterm(self) -> None:
        code = ("import signal, subprocess, sys, pathlib\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
                "p = subprocess.Popen([sys.executable, '-c', 'import signal, time; signal.signal(signal.SIGTERM, "
                "signal.SIG_IGN); time.sleep(120)'])\npathlib.Path(sys.argv[1]).write_text(str(p.pid))\n"
                "import time; time.sleep(120)")
        with mock.patch.object(process, "_stop_tree", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.run_py(code, self.pid_file(), timeout=5, kill_grace_s=5)
        self.assertTrue(wait_gone(self.read_pid()), "the grandchild survived the interruption")

    @POSIX_ONLY
    def test_no_descriptor_is_leaked_by_any_kind_of_run(self) -> None:
        def count() -> int:
            return len(os.listdir("/dev/fd"))

        self.run_py("pass")
        before = count()
        for _ in range(5):
            self.run_py("pass")
            self.run_py("import time; time.sleep(30)", timeout=0.3, kill_grace_s=0.2)
            self.run_py(SPAWN_SLEEPER, self.pid_file())
            self.run_py("print(1)", input_text="x")
            run_process([os.path.join(self.cwd, "missing-program")], cwd=self.cwd, timeout=5)
            with mock.patch.object(process, "_read_output", side_effect=OSError("io")):
                self.run_py("print(1)")
        self.assertLessEqual(count(), before + 1)


@unittest.skipUnless(NT, "Windows handle accounting")
class WindowsHandleTest(RunnerTestCase):
    def handle_count(self) -> int:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        kernel.GetProcessHandleCount.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel.GetProcessHandleCount.restype = wintypes.BOOL
        count = wintypes.DWORD()
        kernel.GetProcessHandleCount(kernel.GetCurrentProcess(), ctypes.byref(count))
        return int(count.value)

    def test_repeated_runs_do_not_accumulate_handles(self) -> None:
        self.run_py("pass")
        before = self.handle_count()
        for _ in range(60):
            self.run_py(SPAWN_SLEEPER, self.pid_file())
            self.run_py("import time; time.sleep(30)", timeout=0.3, kill_grace_s=0.2)
        self.assertLess(self.handle_count() - before, 15)


class FakeContainment:
    """A containment that fails at a chosen step, to exercise the fail-closed paths on every platform."""

    def __init__(self, fail_attach: bool = False, fail_hard_stop: bool = False, always_alive: bool = False) -> None:
        self.real = process._PosixContainment() if not NT else process._WindowsContainment()
        self.fail_attach, self.fail_hard_stop, self.always_alive = fail_attach, fail_hard_stop, always_alive

    def popen_kwargs(self):  # type: ignore[no-untyped-def]
        return self.real.popen_kwargs()

    def attach(self, proc) -> None:  # type: ignore[no-untyped-def]
        if self.fail_attach:
            raise ContainmentError(CONTAINMENT_ERROR)
        self.real.attach(proc)

    def soft_stop(self) -> None:
        if self.fail_hard_stop:
            raise ContainmentError("stop")
        self.real.soft_stop()

    def hard_stop(self) -> None:
        if self.fail_hard_stop:
            raise ContainmentError("stop")
        self.real.hard_stop()

    def members_alive(self) -> bool:
        return True if self.always_alive else self.real.members_alive()

    def close(self) -> None:
        self.real.close()


class FailClosedTest(RunnerTestCase):
    def test_a_containment_failure_returns_the_error_and_the_program_never_finishes_its_work(self) -> None:
        marker = Path(self.cwd) / "ran.txt"
        code = ("import pathlib, sys, time\ntime.sleep(2)\npathlib.Path(sys.argv[1]).write_text('ran')")
        fake = FakeContainment(fail_attach=True)
        with mock.patch.object(process, "_make_containment", return_value=fake):
            result = self.run_py(code, str(marker), timeout=20)
        self.assertEqual(CONTAINMENT_ERROR, result.error)
        self.assertIsNone(result.returncode)
        self.assertIsNone(result.output_sha256)
        self.assertFalse(result.cleanup_failed)
        time.sleep(3)
        self.assertFalse(marker.exists())

    def test_a_cleanup_that_cannot_be_confirmed_sets_cleanup_failed_after_a_timeout(self) -> None:
        fake = FakeContainment(always_alive=True)
        started = time.monotonic()
        with mock.patch.object(process, "_make_containment", return_value=fake):
            result = self.run_py("import time; time.sleep(60)", timeout=0.5, kill_grace_s=0.2)
        self.assertTrue(result.timed_out)
        self.assertTrue(result.cleanup_failed)
        self.assertTrue(result.error)
        self.assertLess(time.monotonic() - started, 0.5 + 0.2 + 2 * process.CONFIRM_WAIT_S + 3)

    def test_a_cleanup_that_cannot_be_confirmed_after_a_normal_exit_is_an_error(self) -> None:
        fake = FakeContainment(always_alive=True)
        with mock.patch.object(process, "_make_containment", return_value=fake):
            result = self.run_py("pass", timeout=10)
        self.assertTrue(result.leftover_terminated)
        self.assertTrue(result.cleanup_failed)
        self.assertEqual(CLEANUP_ERROR, result.error)

    def test_a_stop_that_fails_is_still_bounded_and_reported(self) -> None:
        fake = FakeContainment(fail_hard_stop=True, always_alive=True)
        started = time.monotonic()
        with mock.patch.object(process, "_make_containment", return_value=fake):
            result = self.run_py("import time; time.sleep(6)", timeout=0.5, kill_grace_s=0.2)
        self.assertTrue(result.timed_out)
        self.assertTrue(result.cleanup_failed)
        self.assertLess(time.monotonic() - started, 0.5 + 0.2 + 2 * process.CONFIRM_WAIT_S + 3)


class ExecuteContractTest(RunnerTestCase):
    def capped(self, cap: int):  # type: ignore[no-untyped-def]
        real = process.run_process
        return mock.patch.object(checks, "run_process", side_effect=lambda *a, **k: real(*a, max_output_bytes=cap, **k))

    def command(self) -> str:
        return f'"{PY}" -c "import sys; sys.stdout.write(chr(97) * 50000)"'

    def test_execute_keeps_its_four_value_shape(self) -> None:
        result = execute(Path(self.cwd), f'"{PY}" -c "print(7)"', [], 20)
        self.assertEqual(4, len(result))
        self.assertEqual((0, "7", None), (result[0], result[1].strip(), result[3]))
        self.assertIsInstance(result[2], float)

    def test_execute_detailed_carries_structured_truncation(self) -> None:
        with self.capped(4096):
            detailed = execute_detailed(Path(self.cwd), self.command(), [], 20)
            plain = execute(Path(self.cwd), self.command(), [], 20)
        self.assertTrue(detailed.output_truncated)
        self.assertIsNone(detailed.error)
        self.assertEqual(50000, detailed.output_bytes)
        self.assertEqual(hashlib.sha256(b"a" * 50000).hexdigest(), detailed.output_sha256)
        self.assertEqual((None, "", plain[2], checks.TRUNCATED_ERROR), tuple(plain))
        self.assertIsInstance(plain, ExecuteResultTuple)
        self.assertTrue(plain.result.output_truncated)

    def test_an_empty_argument_is_passed_through_as_before(self) -> None:
        result = execute(Path(self.cwd), f'"{PY}" -c "import sys; print(len(sys.argv))" ""', [], 20)
        self.assertEqual("2", result[1].strip())

    def test_an_out_of_range_timeout_is_an_error_result_never_an_exception(self) -> None:
        for timeout in (0, -1, 10 ** 9):
            with self.subTest(timeout=timeout):
                result = execute(Path(self.cwd), f'"{PY}" -c "print(1)"', [], timeout)
                self.assertIsNone(result[0])
                self.assertIn("could not be started", result[3] or "")
                self.assertNotIn("print", result[3] or "")

    def test_existing_error_texts_are_kept(self) -> None:
        self.assertIn("was not found on PATH", execute(Path(self.cwd), "no-such-program-xyz", [], 5)[3] or "")
        self.assertIn("the command is empty", execute(Path(self.cwd), "", [], 5)[3] or "")
        slow = execute(Path(self.cwd), f'"{PY}" -c "import time; time.sleep(30)"', [], 1)
        self.assertEqual("it timed out after 1 seconds", slow[3])
        self.assertIsNone(slow[0])


class RunCheckEvidenceTest(WorkflowTestCase):
    """Through run_check: incomplete or unclean evidence is never a pass for a parser-bearing check."""

    to_testing = analyzer_tests.AnalyzerRunTest.to_testing
    last = analyzer_tests.AnalyzerRunTest.last

    def run_detail(self, output: str, code: int, **fields: object) -> None:
        detail = ExecutionResult(code, output, 0.0, None, **fields)  # type: ignore[arg-type]
        error = checks.TRUNCATED_ERROR if detail.output_truncated else detail.error
        raw = ExecuteResultTuple(((None if error else code), ("" if error else output), 0.0, error), detail)
        with mock.patch.object(api, "execute", return_value=raw):
            self.wf("run", "favorites", "analyze", expect=1)

    def test_truncated_analyzer_output_is_blocked_never_passed(self) -> None:
        self.to_testing()
        self.run_detail("No issues found!", 0, output_truncated=True, output_bytes=99)
        self.assertEqual("blocked", self.last()["status"])
        self.assertIn(checks.TRUNCATED_ERROR, self.last()["reason"])

    def test_an_unclean_process_tree_is_blocked_for_a_parser_check(self) -> None:
        self.to_testing()
        detail = ExecutionResult(0, "No issues found!", 0.0, None, cleanup_failed=True)
        raw = ExecuteResultTuple((0, "No issues found!", 0.0, None), detail)
        with mock.patch.object(api, "execute", return_value=raw):
            self.wf("run", "favorites", "analyze", expect=1)
        self.assertEqual("blocked", self.last()["status"])

    def test_marker_text_in_real_output_is_not_a_truncation(self) -> None:
        self.to_testing()
        text = "No issues found!\n[... 5 bytes omitted from the retained output ...]\n"
        with mock.patch.object(api, "execute", return_value=(0, text, 0, None)):
            self.wf("run", "favorites", "analyze")
        self.assertEqual("passed", self.last()["status"])

    def test_a_check_without_a_parser_keeps_its_exit_code_verdict_when_truncated(self) -> None:
        self.init(checks=[{"id": "analyze", "command": f'"{PY}" -c "print(1)"', "required": True}])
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
        detail = ExecutionResult(0, "tail line", 0.0, None, output_truncated=True, output_bytes=99, output_sha256="ab" * 32)
        raw = ExecuteResultTuple((None, "", 0.0, checks.TRUNCATED_ERROR), detail)
        with mock.patch.object(api, "execute", return_value=raw):
            self.wf("run", "favorites", "analyze")
        self.assertEqual("passed", self.last()["status"])
        self.assertIn("output truncated at 99 bytes", self.last()["summary"])


class RealRunnerThroughRunCheckTest(WorkflowTestCase):
    """The real runner, through the real `execute`, into `run_check` (nothing in the chain is mocked)."""

    def setup_task(self, parser: bool, command: str) -> None:
        check = {"id": "analyze", "command": command, "required": True}
        if parser:
            check["parser"] = "dart-analyzer"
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

    def last(self) -> dict:
        return self.state()["checks"][-1]

    def small_cap(self):  # type: ignore[no-untyped-def]
        real = process.run_process
        return mock.patch.object(checks, "run_process", side_effect=lambda *a, **k: real(*a, max_output_bytes=4096, **k))

    def test_truncated_analyzer_output_is_blocked(self) -> None:
        self.setup_task(True, f'"{PY}" -c "print(\'x\' * 9000); print(\'No issues found!\')"')
        with self.small_cap():
            self.wf("run", "favorites", "analyze", expect=1)
        self.assertEqual("blocked", self.last()["status"])
        self.assertIn(checks.TRUNCATED_ERROR, self.last()["reason"])

    def test_truncated_output_of_a_check_without_a_parser_keeps_the_exit_code_verdict_and_notes_it(self) -> None:
        self.setup_task(False, f'"{PY}" -c "print(\'x\' * 9000)"')
        with self.small_cap():
            self.wf("run", "favorites", "analyze")
        self.assertEqual("passed", self.last()["status"])
        self.assertIn("output truncated at", self.last()["summary"])

    def contained_failure(self, parser: bool) -> None:
        self.setup_task(parser, f'"{PY}" -c "print(1)"')
        with mock.patch.object(process, "_make_containment", return_value=FakeContainment(fail_attach=True)):
            self.wf("run", "favorites", "analyze", expect=1)
        self.assertEqual("blocked", self.last()["status"])
        self.assertIn(CONTAINMENT_ERROR, self.last()["reason"])

    def test_a_containment_failure_is_blocked_for_a_parser_check(self) -> None:
        self.contained_failure(True)

    def test_a_containment_failure_is_blocked_for_a_check_without_a_parser(self) -> None:
        self.contained_failure(False)

    def test_an_unconfirmed_cleanup_is_blocked_for_a_parser_check(self) -> None:
        self.setup_task(True, f'"{PY}" -c "print(\'No issues found!\')"')
        with mock.patch.object(process, "_make_containment", return_value=FakeContainment(always_alive=True)):
            self.wf("run", "favorites", "analyze", expect=1)
        self.assertEqual("blocked", self.last()["status"])


if __name__ == "__main__":
    unittest.main()
