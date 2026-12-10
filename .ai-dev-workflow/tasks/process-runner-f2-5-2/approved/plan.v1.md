# Implementation Plan: Process runner: F2.5.2

> Spec: v1 · 6981b39f
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Add `aidw/infra/process.py` with `run_process` (contract C5) and route the check path through it via `core/checks.execute_detailed`, with `execute()` kept as a four-value wrapper, so a timed-out check stops its whole process tree, output can never block or exhaust memory, containment or cleanup failure never yields a passing result, and truncation reaches `run_check` as structured data.

## 2. Current Behavior

`core/checks.py` `execute()` (inspected) splits and resolves the command, then calls `subprocess.run(tokens, cwd, capture_output=True, timeout)`: pipes, direct child only killed, full output in memory, stdin inherited. Its only caller is `api.run_check` (`code, output, duration, error = execute(...)`); an `error` already records `blocked`. `infra/gitutil.py` `git_proc` is a separate short-lived caller and stays unchanged. `tests/test_package.py` enforces the layer rules.

## 3. Proposed Solution

- **`infra/process.py`** (new, stdlib only, no `core`/`store`/`api` imports, following the infra style of `infra/gitutil.py`): constants `DEFAULT_MAX_OUTPUT_BYTES` (32 MiB), `DEFAULT_KILL_GRACE_S` (5), a frozen dataclass `ProcessResult` (FR-1 fields incl. `leftover_terminated`, `cleanup_failed`), `_validate()` (one rule, FR-1), `run_process()`, and private helpers `_launch_posix`, `_launch_windows` (suspended start, job object via `ctypes`), `_stop_tree`, `_confirm_empty`, `_read_output` (block reads, digest, head/tail retention, character-boundary cuts), `_temp_file`.
- **`core/checks.py`**: new frozen `ExecutionResult` and `execute_detailed()` (same parsing and resolution as today, then `run_process`, mapping `ProcessResult` fields; the existing error texts for missing and non-executable programs are kept). `execute()` becomes `execute_detailed(...)` returning the four-value tuple, with `error="the output exceeded the retained limit; nothing was verified"` when truncated.
- **`api.run_check`**: the single call site uses `execute_detailed`; for a check with a `parser`, a truncated, errored or `cleanup_failed` result records `blocked` with the stated reason before any parsing; a check without a parser keeps its exit-code verdict and adds the truncation and digest to the summary. No `state["checks"]` field is added (C6: only this call line and the guard immediately around it change).
- Windows containment: `CREATE_SUSPENDED | CREATE_NEW_PROCESS_GROUP`, create job with kill-on-close, assign, then resume the primary thread (`ResumeThread` on the handle obtained through a small `ctypes` `CreateProcessW` wrapper, because `Popen` does not expose the thread handle). Any failure terminates the suspended process and returns the containment error; no uncontained fallback.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/infra/process.py` (new); `.../core/checks.py` (`execute`, `execute_detailed`, `ExecutionResult`); `.../api.py` (`run_check` call site only); `tests/test_process.py` (new); `tests/test_check_integrity.py` and other existing check tests (read-only reuse, additions only); `tests/test_package.py` (layer assertion for the new module); `docs/security.md` or the architecture reference, usage guide and `CHANGELOG.md`. Not touched: `infra/gitutil.py`, `core/gates.py`, `core/evidence.py`, approvals, `store/`, help goldens.

## 5. Implementation Steps

- **S1:** Create `infra/process.py` skeleton: constants, `ProcessResult`, `_validate` and the FR-1 parameter rule, no-leak error texts (FR-1, FR-11; EC-11)
- **S2:** Temporary files, input delivery through a temp file and output reading: block-read digest, `output_bytes`, head/tail retention with the min(1 MiB, cap // 4) head, character-boundary cuts, creation and read failures (FR-5, FR-6, FR-7; EC-3, EC-4, EC-5, EC-14, EC-16, EC-18)
- **S3:** POSIX launch in a new session, timeout with SIGTERM then SIGKILL of the group, normal-exit leftover termination, group-empty confirmation, signal and start-failure results, KeyboardInterrupt cleanup (FR-2, FR-4, FR-8, FR-9; EC-1, EC-2, EC-6, EC-7, EC-8, EC-9, EC-12, EC-15, EC-17)
- **S4:** Windows suspended start, job object assignment, resume, job terminate and empty check, fail-closed containment and cleanup errors (FR-3, FR-4, FR-9; EC-10, EC-17)
- **S5:** `ExecutionResult`, `execute_detailed`, `execute` wrapper with the truncation error, and the `run_check` call-site guard for parser-bearing checks (FR-10, FR-11; EC-13)
- **S6:** Tests in `tests/test_process.py` for every AC including FR-12 (a) to (d), the 50-repetition immediate-child test, fault injection for job creation, assignment, resume and cleanup, parameter boundaries, retention at caps 4096, 100000 and 32 MiB, marker-text-is-not-truncation, and no-leak inspection (AC-1 to AC-17); layer assertion in `tests/test_package.py`
- **S7:** Documentation: usage guide, security reference, CHANGELOG; confirm the help golden is unchanged and no golden diff is needed (FR-13; AC-8)
- **S8:** Record measurements for the plan's evidence: short-program overhead versus the old path, peak memory with a 200 MB output, and total time of the new tests per platform (measured, never estimated)

## 6. Important Technical Decisions

- Files instead of pipes (spec FR-5): chosen over reader threads because it cannot deadlock and needs no threads; cost is temporary disk, which the spec states.
- Combined retention over stdout then stderr (spec FR-6): keeps the engine's current ordering and a single digest.
- A direct `CreateProcessW` through `ctypes` on Windows only: required for the suspended-start thread handle; the POSIX path and all callers see only `run_process`. If `CreateProcessW` argument quoting cannot reproduce `subprocess.list2cmdline` exactly, the code uses `subprocess.list2cmdline` to build the command line, so quoting matches today's behavior.
- `execute()` returns an error on truncation rather than partial output so no legacy caller can mistake partial output for complete output.
- `ValueError` for invalid parameters, never silent clamping.

**Consequential decisions:** Not applicable — no module boundary, public command or storage format is chosen; the only contract involved (C5 `run_process`) is fixed by the owner-accepted split and the approved spec, and the four defaults were accepted by the owner on 2026-12-09.

**Diagrams:** Not applicable — one new module with a linear flow (validate, create temporary files, launch contained, wait or stop the tree, confirm empty, read output, return) is fully described by section 3 and the step list.

**Design analysis:** The function `run_process` is a pure function of its arguments and the program's behavior and keeps no module state; the Windows branch is isolated behind `_launch_windows` so POSIX code never imports `ctypes`; `core/checks.py` depends on `infra/process.py` (downward, allowed), never the reverse; `ProcessResult` and `ExecutionResult` are frozen so callers cannot alter evidence; the single call-site edit in `run_check` follows contract C6.

**Capacity analysis:** Memory is bounded by the cap (default 32 MiB) plus read blocks of 64 KiB; disk is whatever the program writes (stated in the spec, bounded by timeout and free space); time overhead is two temporary files and one process start, measured in S8 and recorded rather than assumed; no threads are created, so there is no thread or handle growth per run; the digest is streamed so cost is linear in output size.

**Failure analysis:** Start failure, containment failure, cleanup failure, temporary-file creation or read failure, timeout, signal death, KeyboardInterrupt and invalid parameters each return a named `error` or raise `ValueError` before any process or file exists (section 7 and EC-1 to EC-18); every failure path closes its files in a `finally` block and terminates any suspended or running group member; a failure of the cleanup itself is reported as `cleanup_failed` and recorded `blocked`.

**Security review:** The runner adds no trust input and confers no authority: it reads no key, passphrase or token, never logs or echoes `argv`, `env` or `input_text`, adds no environment value, and never uses a shell, so arguments cannot be reinterpreted; temporary files are anonymous and owner-only and exist only for the run (they can hold secret-bearing output while a program runs, which the spec states, and they are never written to a record or log); containment and cleanup failures fail closed (blocked, never passed); truncated parser evidence cannot pass; F2.3.2 key custody and the rule that an agent-accessible key cannot establish human authority are untouched.

**Validation strategy:** Each AC maps to a named test in section 8; platform-specific behavior is proven on the CI matrix, not only locally; fault injection forces every failure branch; the 50-repetition immediate-child test and the marker-text test guard the two subtlest risks; measured values (overhead, peak memory, test duration) are recorded as measured, and anything not measured is labelled unavailable.

## 7. Edge Cases

Each EC of the spec is handled by the step named in section 5 and proven by the test named in section 8; start failures and containment or cleanup failures return an `error` (never an exception), invalid parameters raise `ValueError` before any process or file exists, and every path closes its temporary files in a `finally` block. Technical failure scenarios: `ctypes` API missing (containment error), a job already owned by a non-nestable parent (containment error), a process that exits between kill and confirmation (treated as empty), clock changes (monotonic time is used for timeouts).

## 8. Testing Plan

`tests/test_process.py` (new) proves AC-1 to AC-7 and AC-10 to AC-17 with real child programs run through `sys.executable -c`, including the permanent FR-12 tests; fault injection patches the private helpers (`_create_job`, `_assign_job`, `_resume`, `_stop_tree`, `_temp_file`, `_read_output`). `tests/test_check_integrity.py` and the other existing check tests run unchanged and prove AC-8; added cases prove AC-9 and AC-13 (structured truncation versus marker text) through `run_check` with a parser-bearing check. `tests/test_package.py` proves AC-11. Mandatory checks: `unit` (full suite) and `privacy`, plus Ruff and Mypy, run once each on the final source; supported-platform CI (Ubuntu, macOS, Windows, Python 3.9 and 3.13) on the exact candidate proves AC-10. POSIX-only tests are skipped with a stated reason on Windows and Windows-only tests likewise.

## 9. Risks and Dependencies

- Windows job and suspended-start behavior can only be fully proven by the Windows CI jobs; local macOS evidence does not cover it (disclosed; AC-10, AC-12 depend on CI).
- Shared code: only the `run_check` call-site line is edited, so merges with F2.5.1, F2.5.3 and F2.6.2 conflict only in that region (C6); no `state["checks"]` field changes.
- Behavior changes accepted in the spec: closed stdin, leftover termination, truncation blocking parser checks.
- No open dependencies; F2.3.2 consumes the module after integration (C5).

## 10. Expected Result

A check that times out leaves no process behind, a very verbose check neither blocks nor exhausts memory, a containment or cleanup failure or truncated parser evidence is recorded `blocked` and never passed, `execute()` and the help output are unchanged for complete output, and `run_process` is ready for F2.3.2 under contract C5.
