"""Experimental POSIX verification in private clones.

Run on a clean committed tree with WORKERS OUTPUT HISTORY_JSONL SKIP_POLICY_JSON.
This cannot qualify detached processes that evade both sampling and handle inspection.
The configured serial command remains authoritative.
"""
from collections import defaultdict
import json
import os
from pathlib import Path
if os.name == "posix":
    import resource
import shutil
import signal
import subprocess
import sys
import time
import unittest

SERIAL = {"test_process"}

def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item

def discover():
    loader = unittest.TestLoader()
    tests = list(flatten(loader.discover("tests")))
    if loader.errors:
        raise RuntimeError(loader.errors)
    ids = [case.id() for case in tests]
    if len(set(ids)) != len(ids):
        raise RuntimeError("Duplicate discovery IDs")
    return tests

def worker(shard):
    wanted = json.loads((shard / "planned.json").read_text())
    sys.path.insert(0, str(Path("tests").resolve()))
    loader = unittest.TestLoader()
    cases = list(flatten(loader.loadTestsFromNames(wanted)))
    if loader.errors:
        raise RuntimeError("Worker could not load its assigned cases")
    from git_attribution import origins
    loaded = origins(cases)
    actual = [case.id() for case in cases]
    if actual != wanted:
        raise RuntimeError("Worker discovery differed from its ordered assignment")

    class Result(unittest.TextTestResult):
        def __init__(self, *args, **kw):
            super().__init__(*args, **kw)
            self.starts = []
            self.times = {}
        def startTest(self, test):
            self.starts.append(test.id())
            self.start = time.monotonic()
            super().startTest(test)
        def stopTest(self, test):
            self.times[test.id()] = time.monotonic() - self.start
            super().stopTest(test)

    result = unittest.TextTestRunner(verbosity=1, resultclass=Result).run(unittest.TestSuite(cases))
    report = {
        "origins": {**loaded, **origins(cases)},
        "started": result.starts, "seconds_by_case": result.times,
        "skips": [(case.id(), reason) for case, reason in result.skipped],
        "failure_ids": [case.id() for case, _ in result.failures],
        "error_ids": [case.id() for case, _ in result.errors],
        "expected_failures": [case.id() for case, _ in result.expectedFailures],
        "unexpected_successes": [case.id() for case in result.unexpectedSuccesses],
        "success": result.wasSuccessful() and result.starts == wanted,
    }
    (shard / "result.json").write_text(json.dumps(report, indent=2))
    raise SystemExit(0 if report["success"] else 1)

def processes():
    args = ["ps", "-axo", "pid=,ppid=,pgid=,rss=,lstart="]
    rows = {}
    for line in subprocess.check_output(args, text=True, timeout=5).splitlines():
        fields = line.split(maxsplit=4)
        if len(fields) == 5:
            pid, parent, group, rss = map(int, fields[:4])
            rows[pid] = (parent, group, rss, fields[4])
    return rows

def sample(groups, seen):
    table = processes()
    owned = {pid for pid, (_, group, _, _) in table.items() if group in groups}
    while True:
        added = {pid for pid, (parent, _, _, _) in table.items() if parent in owned} - owned
        if not added:
            break
        owned |= added
    seen.update((pid, table[pid][3]) for pid in owned)
    return sum(table[pid][2] for pid in owned)

def stop(children):
    # An exited leader says nothing about other members of its private session.
    pending = {child.pid: child for child in children}
    for sig in (signal.SIGTERM, signal.SIGKILL):
        for pid in list(pending):
            try:
                os.killpg(pid, sig)
            except ProcessLookupError:
                pending.pop(pid)
        end = time.monotonic() + 3
        while pending and time.monotonic() < end:
            for pid, child in list(pending.items()):
                child.poll()
                try:
                    os.killpg(pid, 0)
                except ProcessLookupError:
                    pending.pop(pid)
                except PermissionError:
                    # On Darwin a group with only a departing leader can reject signal 0.
                    # Require both a reaped leader and an independent process-table check.
                    if child.poll() is not None and not any(row[1] == pid for row in processes().values()):
                        pending.pop(pid)
            if pending:
                time.sleep(.04)
    for child in children:
        child.wait(timeout=1)
    if pending:
        raise RuntimeError("Worker group cleanup unconfirmed")


def remaining(deadline):
    left = deadline - time.monotonic()
    if left <= 0:
        raise TimeoutError("Combined verification budget exhausted")
    return left


def cpu_seconds():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    self_usage = resource.getrusage(resource.RUSAGE_SELF)
    return usage.ru_utime + usage.ru_stime + self_usage.ru_utime + self_usage.ru_stime

def setup_command(argv, env, deadline, cwd=None):
    remaining(deadline)
    leader = subprocess.Popen(argv, env=env, cwd=cwd, start_new_session=True)
    try:
        code = leader.wait(timeout=remaining(deadline))
        if code:
            raise subprocess.CalledProcessError(code, argv)
        if any(row[1] == leader.pid for row in processes().values()):
            raise RuntimeError("Setup helper outlived its command")
    finally:
        stop([leader])


def inspect_scratch(shards, groups, seen, deadline):
    rows = processes()
    surviving = sorted(pid for pid, born in seen if pid in rows and rows[pid][3] == born)
    for pid, (_, group, _, _) in rows.items():
        if group in groups and pid not in surviving:
            surviving.append(pid)
    # Look for open files under this phase's isolated homes / temp roots as a second cleanup observation.
    open_scratch = []
    lsof = shutil.which("lsof")
    if not lsof:
        raise RuntimeError("Required scratch inspection unavailable")
    for shard in shards:
        check = subprocess.run([lsof, "-nP", "-t", "+D", str(shard)], capture_output=True, text=True, timeout=min(20, remaining(deadline)))
        if check.returncode not in (0, 1) or check.stderr or (not check.stdout and check.returncode == 0):
            raise RuntimeError('Scratch inspection inconclusive')
        if not all(line.isdigit() for line in check.stdout.splitlines()):
            raise RuntimeError("Malformed inspection result")
        open_scratch.extend(int(line) for line in check.stdout.splitlines() if line.isdigit())
    return surviving, sorted(set(open_scratch))


def wait_workers(children, finish, seen, at, deadline):
    groups = {child.pid for child in children}
    peak = 0
    while len(finish) < len(children):
        for i, child in enumerate(children):
            if i not in finish and child.poll() is not None:
                finish[i] = round(time.monotonic() - at, 3)
        if len(finish) < len(children):
            peak = max(peak, sample(groups, seen))
            time.sleep(min(.5, remaining(deadline)))
        remaining(deadline)
    if any(row[1] in groups for row in processes().values()):
        raise RuntimeError("Worker descendants survived their leader")
    return peak


def launch_phase(buckets, out, phase, deadline, revision):
    remaining(deadline)
    at = time.monotonic()
    cpu = cpu_seconds()
    children = []
    finish = {}
    shards = []
    seen = set()
    peak = 0
    try:
        for slot, ids in enumerate(buckets):
            remaining(deadline)
            shard = out / f"{phase}-{slot}"
            shard.mkdir()
            shards.append(shard)
            tmp = shard / "tmp"
            home = shard / "home"
            tmp.mkdir()
            home.mkdir()
            (shard / "planned.json").write_text(json.dumps(ids, indent=2))
            env = {
                **os.environ, "HOME": str(home), "TMPDIR": str(tmp), "TMP": str(tmp), "TEMP": str(tmp),
                "XDG_CONFIG_HOME": str(home / ".config"), "AI_DEV_WORKFLOW_HOME": str(home / ".ai-dev-workflow"),
                "PYTHONDONTWRITEBYTECODE": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            }
            for key in list(env):
                if key.startswith(("GIT_TRACE", "GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")) or key in {
                    "PYTHONPATH", "PYTHONHOME", "AIDW_GIT_ATTRIBUTION", "AIDW_UPDATE_GOLDEN", "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
                    "GIT_CONFIG_COUNT", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"}:
                    env.pop(key)
            # The experiment accepts committed, clean source only. Avoid sharing even ignored scratch files.
            checkout = shard / "source"
            setup_command(["git", "clone", "--quiet", "--no-local", "--no-checkout", "--",
                           str(Path.cwd()), str(checkout)], env, deadline)
            setup_command(["git", "checkout", "--quiet", "--detach", revision], env, deadline, checkout)
            with (shard / "run.log").open("w") as log:
                child = subprocess.Popen([sys.executable, str(checkout / 'tools/parallel_suite.py'), '--worker', str(shard)], cwd=checkout,
                                         env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            children.append(child)
        peak = wait_workers(children, finish, seen, at, deadline)
    except BaseException as error:
        (out / (phase + "-failure.json")).write_text(json.dumps({"failure": type(error).__name__,
                                                               "launched": len(children)}))
        raise
    finally:
        # Cleanup has a separate bounded grace interval. It never extends the success deadline.
        try:
            stop(children)
        finally:
            try:
                surviving, open_scratch = inspect_scratch(shards, {child.pid for child in children}, seen,
                                                         time.monotonic() + 20)
                evidence = {"survivors": len(surviving), "open_handles": len(open_scratch)}
                (out / (phase + "-cleanup.json")).write_text(json.dumps(evidence))
                if surviving or open_scratch:
                    raise RuntimeError("Scratch cleanup incomplete")
            except BaseException as problem:
                (out / "inspection-failed.json").write_text(json.dumps({"error": type(problem).__name__}))
                raise
    remaining(deadline)
    reports = []
    for i, shard in enumerate(shards):
        path = shard / "result.json"
        reports.append({"slot": i, "elapsed_seconds": finish[i], "exit_code": children[i].returncode,
                        "result": json.loads(path.read_text()) if path.exists() else None})
    return {"phase": phase, "seconds": time.monotonic() - at, "cpu_seconds": cpu_seconds() - cpu,
            "peak_descendant_rss_mib": peak / 1024.0, "observed_survivors": surviving,
            "open_scratch_pids": sorted(set(open_scratch)), "inspected_scratch_handles": True, "workers": reports}

def run(count, out, history, policy):
    deadline = time.monotonic() + 2700
    if not 1 <= count <= 16:
        raise ValueError("Expected 1 to 16 isolated workers")
    expected = json.loads(policy.read_text())
    if expected.get("platform") != sys.platform or not isinstance(expected.get("skips"), list):
        raise ValueError("A matching platform skip policy is required")
    if os.name != "posix":
        raise RuntimeError("This experiment requires POSIX process-group isolation")
    if subprocess.check_output(["git", "status", "--porcelain"], timeout=remaining(deadline)):
        raise RuntimeError("The isolated experiment requires a clean committed checkout")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, timeout=remaining(deadline)).strip()
    tests = discover()
    by_module = defaultdict(list)
    for case in tests:
        by_module[type(case).__module__].append(case.id())
    weights = {}
    for line in history.open():
        event = json.loads(line)
        if event.get("event") == "test":
            weights[event["id"]] = event["wall"]
    estimate = {name: sum(weights.get(test, 0.3) for test in ids) for name, ids in by_module.items()}
    costs = [0.0] * count
    assigned = [[] for _ in range(count)]
    for name in sorted(set(by_module) - SERIAL, key=lambda name: (-estimate[name], name)):
        slot = min(range(count), key=lambda i: (costs[i], i))
        assigned[slot].append(name)
        costs[slot] += estimate[name]
    def ids_for(modules):
        return [case.id() for case in tests if type(case).__module__ in modules]
    out = out.resolve()
    if Path.cwd().resolve() in out.parents:
        raise ValueError("Use scratch storage outside the checkout")
    out.mkdir(mode=0o700)
    try:
        _finish(out, tests, ids_for, assigned, costs, deadline, expected, revision)
    finally:
        if (out / "inspection-failed.json").exists():
            raise RuntimeError("Inspection failed. Preserve private scratch for manual recovery.")
        for shard in out.iterdir():
            if shard.is_dir() and not shard.is_symlink():
                for name in ("home", "tmp", "source"):
                    path = shard / name
                    if path.exists():
                        shutil.rmtree(path)


def exact_skips(results, expected):
    skips = [skip for result in results for skip in result["skips"]]
    return sorted(skips) == sorted(expected["skips"])


def _finish(out, tests, ids_for, assigned, costs, deadline, expected, revision):
    first = launch_phase([ids_for(modules) for modules in assigned], out, "parallel", deadline, revision)
    second = launch_phase([ids_for(SERIAL)], out, "serial", deadline, revision)
    results = [w for phase in (first, second) for w in phase["workers"]]
    ids = [case.id() for case in tests]
    started = [name for w in results if w["result"] for name in w["result"]["started"]]
    success = (sorted(ids) == sorted(started) and
               all(w["exit_code"] == 0 and w["result"] and w["result"]["success"] for w in results) and
               not any(p["observed_survivors"] or p["open_scratch_pids"] for p in (first, second)))
    skips = [skip for w in results if w["result"] for skip in w["result"]["skips"]]
    success = (success and exact_skips([w["result"] for w in results], expected) and
               all(p["inspected_scratch_handles"] for p in (first, second)) and
               all(not w["result"]["expected_failures"] for w in results) and time.monotonic() <= deadline)
    summary = dict(success=success, discovered=len(ids), started=len(started), skipped=len(skips),
                   modules_by_worker=assigned, predicted_worker_cost_seconds=costs, serial_modules=sorted(SERIAL),
                   total_seconds=first["seconds"] + second["seconds"],
                   total_cpu_seconds=first["cpu_seconds"] + second["cpu_seconds"],
                   peak_descendant_rss_mib=max(first["peak_descendant_rss_mib"], second["peak_descendant_rss_mib"]),
                   phases=[first,second], skipped_ids=skips, inventory=ids)
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps({k:v for k,v in summary.items() if k not in ("phases","inventory","skipped_ids","modules_by_worker")}))
    raise SystemExit(0 if success else 1)

if __name__ == "__main__":
    if sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]))
    else:
        def terminated(*_):
            raise KeyboardInterrupt()
        signal.signal(signal.SIGTERM, terminated)
        run(int(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
