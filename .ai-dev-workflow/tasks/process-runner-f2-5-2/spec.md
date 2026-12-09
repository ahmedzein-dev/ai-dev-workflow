# Feature Spec: Process Runner (F2.5.2)

---

## 1. Requirements

**Interaction and effort:** No command, option, output format or help text changes. Check runs behave as before for any command that finishes in time and produces output that fits the retention cap. The behavior changes are: a timed-out check now stops the whole process tree (not only the direct child), a check that prints a lot of output can no longer block or exhaust memory, and a check no longer inherits the engine's standard input. These are internal reliability changes; the effort for an agent or owner is unchanged. The engine gains one shared, tested way to run an external program (`run_process`), which F2.3.2 uses for signing and verification instead of writing its own subprocess code. Simpler alternative considered and rejected: keep `subprocess.run` and only add `start_new_session`; it fixes neither the Windows process tree nor the blocked pipe nor memory.

**Goal (one sentence):**
An external program started by the engine (a configured check today, signing tools next) runs in its own process group or job, is killed as a group on timeout, can never block on a full output pipe, and returns bounded output with a full-output digest.

**User story:**
As an engineering owner, I want a timed-out test run to leave no stray processes and a very verbose run to neither hang nor exhaust memory, so that evidence from `run` is trustworthy and the same runner can be reused by later features.

**Functional requirements:**
- **FR-1:** (new module) Add `aidw/infra/process.py` (infrastructure layer, standard library only) exporting `run_process(argv, *, cwd, env=None, timeout, input_text=None, max_output_bytes=DEFAULT_MAX_OUTPUT_BYTES, kill_grace_s=DEFAULT_KILL_GRACE_S)` (defaults: 32 MiB retained output and a 5 second termination grace) returning a frozen `ProcessResult` with: `returncode` (None when the program never produced one), `signal` (POSIX signal number when the program died from a signal, else None), `timed_out` (bool), `error` (None, or a short reason string when the program could not be started or was stopped), `output` (str), `output_truncated` (bool), `output_bytes` (total bytes written by the program), `output_sha256` (hex digest of the full output) and `duration_s`. The signature is interface contract C5 of the Bundle 3 split and does not change without owner review. `argv` is a list and is never interpreted by a shell. A non-list `argv`, an empty list or a non-existent `cwd` raises `ValueError` before anything starts.
- **FR-2:** (process group, POSIX) On POSIX the program starts in a new session (`start_new_session=True`) so it leads its own process group.
- **FR-3:** (job object, Windows) On Windows the program starts with `CREATE_NEW_PROCESS_GROUP` and is assigned to a job object created through `ctypes` with the kill-on-job-close limit, so the whole tree can be terminated. If the job object cannot be created or the assignment fails, the runner falls back to `taskkill /T /F /PID` on timeout and reports the fallback in `error` only when it also fails. The runner never raises because of a missing Windows API.
- **FR-4:** (timeout) When `timeout` seconds pass, the runner stops the whole tree: on POSIX it sends SIGTERM to the process group, waits `kill_grace_s`, then sends SIGKILL to the group; on Windows it terminates the job. It then reaps the direct child, sets `timed_out=True`, `returncode=None`, `error="it timed out after N seconds"` (the message the engine already uses) and still returns the output written before the kill. No stray child that was in the group survives the call.
- **FR-5:** (no output blocking) Standard output and standard error go to two anonymous temporary files (never pipes), so a program that writes more than a pipe buffer cannot block. `output` is the decoded standard output followed by the decoded standard error, exactly the order and decoding the engine uses today (UTF-8, falling back to the locale encoding with replacement). The files are created with owner-only permissions where the platform supports it and are deleted before the function returns, also on every error path.
- **FR-6:** (bounded memory and digest) The full output is never held in memory. The runner reads each file in blocks to compute `output_sha256` over standard output followed by standard error and `output_bytes` (their combined size), and returns `output` unchanged when `output_bytes <= max_output_bytes` (default 32 MiB). When larger, `output` is the first 1 MiB, a one-line marker stating how many bytes were omitted, and the last (`max_output_bytes` minus 1 MiB, at most 8 MiB) bytes, with `output_truncated=True`. Truncation never splits a decoded character (the cut is moved to a character boundary).
- **FR-7:** (standard input) The program's standard input is the null device unless `input_text` is given, in which case it receives exactly that text (UTF-8) and then end of input. A program that waits for input therefore ends instead of hanging.
- **FR-8:** (start failures and exits) A program that cannot be found or started returns `returncode=None` and `error` set (the same texts `execute` returns today for a missing or non-executable program), never an exception. A normal exit returns its code. A program that dies from a signal on POSIX returns `returncode` as the negative signal number and `signal` as that number. `duration_s` is the elapsed wall time.
- **FR-9:** (leftover processes) When the direct child exits normally but members of its process group or job are still running, the runner terminates them (SIGKILL to the group on POSIX; job close on Windows) before returning and sets `leftover_terminated=True` on the result. A check therefore cannot leave a background process that keeps running after its evidence was recorded. A deliberately detached process (a new session or its own job) is outside this guarantee and is documented.
- **FR-10:** (check path integration) `core/checks.execute(repo, command, extra, timeout)` keeps its exact signature and return shape (`code, output, duration, error`). It parses and resolves the command as today and calls `run_process`; its `error` strings and `code` meaning are unchanged. `api.run_check` and every caller of `execute` are unchanged except that an analyzer-parsed check (`parser: dart-analyzer`) whose output was truncated is recorded as `blocked` with the reason "the analyzer output exceeded the retained limit; nothing was verified" and never as passed (fail closed). No other check semantics change.
- **FR-11:** (shared runner for later features) `run_process` is the only subprocess entry point the check path uses; F2.3.2 imports it for `ssh-keygen` and GPG calls. `infra/gitutil.py` `git_proc` is unchanged (short-lived git calls, outside this feature).
- **FR-12:** (permanent Windows regression tests) Add tests that reproduce the two failures found by the Windows trial (D-037 FA-3) and run on every CI platform: (a) a program that starts a child (a Python launcher-style parent spawning a grandchild that records its PID and sleeps) and exceeds its timeout leaves no surviving grandchild; (b) a program that writes at least 1 MiB to standard output and 1 MiB to standard error before exiting completes within its timeout with the correct `output_sha256`. Both are kept permanently.
- **FR-13:** (documentation) Update `docs/security.md` or the architecture reference where subprocess behavior is described, the usage guide (timeouts now stop the whole tree; standard input is closed), the CHANGELOG, and the findings register (TD-11 and TD-12 resolved with this task's commit, test file and closure as evidence only after closure).

**Out of scope (do NOT build):** Resource limits (CPU, memory, file descriptors; later phases); environment filtering or sandboxing of the child; a shell mode; capturing output of detached daemons; per-check working directories (TD-07); `failure_kind` result fields, tool versions and output-hash recording in `state.json` (F2.5.1 records them; this task only returns the values); the trust gate (F2.6.2); a streaming API for live output; changes to `git_proc`; the check-freshness logic (F2.5.3); any new CLI option.

**Dependency assumptions:** Designed on `phase-1/foundations` (P-C closed, MVP 49 / 64). F2.3.2 consumes `run_process` through contract C5; F2.6.2 adds one trust call before `execute`; F2.5.1 adds result fields after it; neither edits `infra/process.py`. The runner changes no approval, evidence, context or fingerprint semantics.

**Affected requirements:** F2.5.2 in the Practical MVP roadmap (TD-11 timeouts kill only the direct child, TD-12 output held in memory; permanent regression tests for both Windows controller failures, D-037 FA-3); Bundle 3 contract C5 (shared process runner for F2.3.2) and C6 (single call site in the check path); AI-3 (failure causes) is served by returning raw exit and signal facts that F2.5.1 records.

**Impact notes:** New `infra/process.py` (runner, Windows job object through `ctypes`); `core/checks.py` `execute()` becomes a thin wrapper that keeps its signature; one added fail-closed rule in `api.run_check` for truncated analyzer output; new `tests/test_process.py` and additions to the existing check tests; documentation (usage guide, security reference, CHANGELOG). No change to state schema, approvals, evidence, contexts, fingerprints, CLI options or help text.

**Relevant questions:** Which platform behaviors differ (POSIX sessions and process groups, Windows jobs and the nested-job case on CI runners), what output volume is realistic (verbose test runs), what a check does with standard input, and what happens to background processes. Network and user-interface questions are not applicable to a local command line engine.

**Applicable NFRs:** Python 3.9 standard library only (`ctypes` on Windows only); retained memory bounded by the cap regardless of output size; no shell; anonymous owner-only temporary files removed on every path; no secret persisted by the runner; deterministic result for the same program output; Windows, macOS and Ubuntu on Python 3.9 and 3.13 in CI; run overhead for a short-lived program is the process start plus file creation (measured and recorded in the plan; no bound is claimed before measurement).

**Failure cases:** A program that cannot start, cannot be found, ignores termination, spawns children, closes or never reads standard input, writes more than a pipe buffer or more than the cap, dies from a signal, leaves background processes, runs where a job object cannot be created, or is interrupted each produce the specified result or a named error with no leftover temporary file and no surviving group member (EC-1 to EC-15).

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | A program exceeds its timeout and has a grandchild in the same group | The whole group or job is stopped; the grandchild is gone when the call returns; `timed_out=True` |
| EC-2 | A program ignores SIGTERM | SIGKILL to the group after `kill_grace_s`; the call still returns within timeout plus grace plus a small bound |
| EC-3 | A program writes more than 1 MiB to each of stdout and stderr | No blocking, the full digest and byte count are correct, nothing but the cap is held in memory |
| EC-4 | Output is larger than the cap | `output_truncated=True`, head and tail kept with an omitted-bytes marker, the digest covers the full output, cuts fall on character boundaries |
| EC-5 | Output is not valid UTF-8 | Decoded with the locale encoding and replacement, as today; digest is over the raw bytes |
| EC-6 | The program does not exist, is not executable or cannot start | `returncode=None`, `error` set with the existing wording, no exception, no leftover temporary file |
| EC-7 | The program reads standard input | It gets the null device (immediate end of input) or exactly `input_text`; it never waits on the engine's terminal |
| EC-8 | The program dies from a signal | `returncode` negative, `signal` set (POSIX); on Windows a plain exit code |
| EC-9 | The direct child exits but a background process stays in its group | The leftover is terminated and `leftover_terminated=True`; a detached process (own session or job) is not affected and is documented |
| EC-10 | Job object creation fails or the process is already in another job (a CI runner) | Nested jobs are used where the platform allows; otherwise the `taskkill /T /F` fallback runs on timeout; no exception |
| EC-11 | A zero or negative timeout, an empty argv, a non-list argv or a missing cwd | `ValueError` before any process starts |
| EC-12 | The run is interrupted (KeyboardInterrupt) | The group or job is stopped, temporary files are deleted, the exception propagates |
| EC-13 | An analyzer-parsed check produces truncated output | Recorded `blocked` with the stated reason, never passed |
| EC-14 | Output contains a secret | Nothing is persisted by the runner (anonymous temporary files are removed); redaction stays in `run_check` as today |
| EC-15 | Very short-lived program | No measurable overhead beyond the process start; digest of empty output is the empty-string digest |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** `infra/gitutil.py`, `core/gates.py`, `core/evidence.py`, approvals and trust code, `store/` schemas, historical task records, closed tasks, roadmap and progress files, other worktrees and the installed engine.
- **Public contracts:** Every command, option, JSON key and help text (the help golden must be byte-identical; no golden approval is needed). The signature and return shape of `execute`. The `run_process` signature (contract C5). Existing check result fields in `state["checks"]` and the evidence and context rules.
- **Allowed packages:** Python 3.9 standard library (`subprocess`, `signal`, `tempfile`, `hashlib`, `ctypes` on Windows only). No new packages.
- **Architecture:** `infra/process.py` imports nothing from `core`, `store` or `api` (layer rules enforced by `tests/test_package.py`); `core/checks.py` is the only core caller in this task. `run_check` regions owned by F2.5.1, F2.5.3 and F2.6.2 are not touched (contract C6).
- **Preserved guarantees:** No shell is used; check commands remain split and resolved as today; output redaction in `run_check` stays; the unit check semantics, `analyzer_verdict` outcomes and exit-code handling are unchanged for outputs within the cap; no secrets are written to disk by the runner.
- **Scope:** Only F2.5.2. No resource limits, no new CLI, no change to evidence or approval semantics.
- **Owner decisions approved with this spec:** the 32 MiB retention cap, the 5 second SIGTERM grace, closing standard input by default, and terminating leftover group members after a normal exit (FR-9).
- **If anything is unclear:** Stop and ask. Seek owner review if the contract C5 signature or any of those four values needs to differ.

---

## 4. Acceptance Criteria

- **AC-1:** Given a program that spawns a long-sleeping grandchild and a short timeout, when `run_process` runs it, then it returns `timed_out=True` and the grandchild process no longer exists (FR-2, FR-3, FR-4, FR-12a, EC-1).
- **AC-2:** Given a program that writes 1 MiB to each of stdout and stderr, when it runs with a short timeout, then it exits without timing out and `output_sha256` and `output_bytes` equal the values computed independently (FR-5, FR-6, FR-12b, EC-3).
- **AC-3:** Given output larger than the cap, when it runs, then `output_truncated` is true, the head, marker and tail are returned, the digest covers the full output and peak Python memory stays below a stated bound (FR-6, EC-4).
- **AC-4:** Given a program that reads standard input, when it runs without `input_text`, then it ends at once; with `input_text` it receives exactly that text (FR-7, EC-7).
- **AC-5:** Given a missing, non-executable or unstartable program, an invalid argument or a signal death, when `run_process` runs, then it returns the specified result or raises `ValueError` and leaves no temporary file (FR-1, FR-8, EC-6, EC-8, EC-11).
- **AC-6:** Given a program that ignores SIGTERM, when the timeout passes, then it is killed after the grace period and the call returns within the stated bound (FR-4, EC-2; POSIX).
- **AC-7:** Given a direct child that exits while a background process remains in its group, when the run ends, then the leftover is terminated and reported (FR-9, EC-9).
- **AC-8:** Given every existing check test, when run against the new `execute`, then all pass unchanged, `execute` returns the same tuple shape and messages, and the help golden is byte-identical (FR-10).
- **AC-9:** Given an analyzer-parsed check whose output is truncated, when `run` records it, then the result is `blocked` with the stated reason and never passed (FR-10, EC-13).
- **AC-10:** Given the Windows and POSIX CI matrix, when the new tests run, then they pass on Ubuntu, macOS and Windows with Python 3.9 and 3.13 (FR-3, FR-12).
- **AC-11:** Given the repository after the change, when `check` and the package layer test run, then `infra/process.py` imports nothing from `core`, `store` or `api` and no other module starts a subprocess for checks (FR-11).

**Done when:**
- [ ] All requirements implemented and every edge case handled as specified
- [ ] The two Windows regression tests (FR-12) and the new `tests/test_process.py` pass, and the existing check tests pass unchanged
- [ ] Documentation, usage guide and CHANGELOG are updated; the help golden is byte-identical
- [ ] Full suite, privacy scan, Ruff, Mypy and supported-platform CI pass on the exact candidate, and the review required by the resolved depth finds no unresolved blocking issue
