"""Disposable hosted diagnostics. Only case IDs and bounded security classifications leave the job."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

root = Path.cwd().resolve()
sys.path.insert(0, str(root / "tests"))
names = [name for name, _ in json.loads((root / "tools/parallel-darwin-skips.json").read_bytes())["skips"]
         if not name.startswith("test_analyzer_verdict.")]
names.extend(["test_evidence_v2." + name for name in ("WindowsPermissionTest", "LogTest", "RetentionTest")])
names.extend(["test_foundation_security.WindowsAccess", "test_foundation_security.LogLifecycle"])


def flatten(suite):
    for case in suite:
        if isinstance(case, unittest.TestSuite):
            yield from flatten(case)
        else:
            yield case


def git(*args):
    return subprocess.check_output(["git", *args], timeout=30).decode().strip()


loader = unittest.TestLoader()
exclude = {"test_a_link_with_a_log_name_is_never_removed", "test_a_directory_writable_by_others_is_refused"}
cases = [c for c in flatten(loader.loadTestsFromNames(names)) if c._testMethodName not in exclude]
ids = [c.id() for c in cases]
if loader.errors or len(ids) != len(set(ids)) or len(ids) != 33:
    raise RuntimeError("Native inventory mismatch: " + str(len(ids)))
if sys.argv[1:] == ["--list"]:
    print(json.dumps(ids))
    sys.exit(0)
if (os.name != "nt" or sys.platform != "win32" or sys.implementation.name != "cpython"
        or sys.argv[1] != "%s.%s" % sys.version_info[:2] or sys.argv[1] not in ("3.9", "3.13")):
    raise RuntimeError("Wrong native runtime")
if git("rev-parse", "HEAD") != os.environ["GITHUB_SHA"] or git("status", "--porcelain"):
    raise RuntimeError("Checkout mismatch")
from git_attribution import origins
from aidw.store import trust
origins(cases)
profile = trust.account_home().resolve()
print("native", sys.version_info[:3], git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}"))


def explain(exc):
    seen = set()
    while exc and id(exc) not in seen:
        seen.add(id(exc))
        tb = exc.__traceback__
        while tb:
            frame = tb.tb_frame
            loc = frame.f_locals
            code = frame.f_code.co_name
            if frame.f_globals.get("__name__") in ("aidw.store.windows_logs", "aidw.store.logs"):
                info = dict(function=code, line=tb.tb_lineno, category=type(exc).__name__)
                path = loc.get("path")
                if isinstance(path, Path):
                    kind = "real" if path == profile or profile in path.parents and "home" not in path.parts else "fixture"
                    part = "home"
                    if ".ai-dev-workflow" in path.parts:
                        level = len(path.parts) - path.parts.index(".ai-dev-workflow")
                        part = {1:"app",2:"logs",3:"project"}.get(level, "file")
                    info.update(account=kind, component=part)
                if code == "_validate_grant":
                    sid = loc["sid"]
                    category = {"S-1-1-0":"everyone", "S-1-5-32-545":"users", "S-1-5-11":"authenticated",
                                "S-1-15-2-1":"app-packages", "S-1-15-2-2":"restricted-packages"}.get(sid, "other")
                    for prefix, group in (("S-1-5-21-", "account"), ("S-1-5-80-", "service"),
                                          ("S-1-15-3-", "capability"), ("S-1-15-2-", "package"),
                                          ("S-1-5-32-", "builtin"), ("S-1-5-82-", "app-pool")):
                        if sid.startswith(prefix):
                            category = group
                    info.update(ace=loc["kind"], mask=hex(loc["mask"]), trustee=category,
                                allowed=sid in loc["allowed"])
                print("GUARD", json.dumps(info))
            tb = tb.tb_next
        exc = exc.__context__


class Result(unittest.TextTestResult):
    def addError(self, test, err):
        explain(err[1])
        print("ERROR", test.id(), err[0].__name__)
        super().addError(test, err)

    def addFailure(self, test, err):
        explain(err[1])
        print("FAIL", test.id(), err[0].__name__)
        super().addFailure(test, err)

    def addSuccess(self, test):
        print("PASS", test.id())
        super().addSuccess(test)


result = unittest.TextTestRunner(stream=io.StringIO(), resultclass=Result).run(unittest.TestSuite(cases))
print("native-result", result.testsRun, len(result.skipped), len(result.errors), len(result.failures))
if (not result.wasSuccessful() or result.testsRun != len(ids) or result.skipped or result.expectedFailures
        or git("status", "--porcelain") or git("rev-parse","HEAD") != os.environ["GITHUB_SHA"]):
    raise SystemExit(1)
