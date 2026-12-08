# Final Report: Close the wrapper-prefix false-pass path in check command validation

## 1. Overall Status

**Status:** Completed

Candidate: commit `90234acf561ff9f0e13ee902e9a18e7f05bd03a4` on `fix/check-execution-integrity` and the CI-candidate branch. Source fingerprint of the recorded `unit` and `privacy` results: `5f31622e1ad82e79651abbb27d5bee6220b96f091230e4044122937e5fcf28ff`. The records are committed afterwards and do not change the source.

## 2. What Was Implemented

`command_problem` no longer guesses which words behind a wrapper are option values. A fixed grammar is accepted (`env [-i] [-u NAME] [NAME=value]`, `nice [-n N]`, `timeout DURATION`, bare `nohup`, `time`, `exec`, `sudo`, `xargs`, `setsid`, `stdbuf`, `arch`, `caffeinate`); every other wrapper option, a wrapper with no command, wrappers that take their own argument first (`flock`, `chroot`, `taskset`, `script`, `ionice`, `chrt`, `doas`, `watch`, `unbuffer`, `builtin`, `eval`, `command`) and odd `timeout` durations are refused. The word a chain finally starts is checked like a first word (explicit-shell scan, `-c` script rule, builtins). Absolute-path wrappers are wrappers; relative-path programs are not. Changelog and `docs/configuration.md` name the forms. Only `core/command.py`, `tests/test_check_integrity.py` and those two documents changed.

## 3. Specification Compliance

All 7 AC, 6 EC and 7 Done-when items are Passed. The reproduction `env -u X sh -c exit 3` (and five related forms) was accepted on `d7f5a43` and is refused now.

## 4. Testing Results

`unit` (432 tests, 7 skipped) and `privacy` passed through the engine on the final code; ruff and mypy clean; public names, goldens and pins unchanged. CI run 48043050805 on the exact commit `90234ac`: 7 of 7 jobs passed (lint; ubuntu-24.04, macos-latest, windows-latest on Python 3.9 and 3.13).

## 5. Code Audit

Three focused independent review rounds of the changed code only. Findings: four Critical false-pass paths (wrappers with their own argument, odd timeout durations, odd env assignment names, and a regression of path-qualified wrappers introduced by an intermediate fix) and one Important wrong refusal (`./script`); all Fixed with regression tests; the last round found no remaining false pass or wrong refusal. Deferred Minor: builtins outside a wrapper chain that are not listed (`export`, `exit`, `source`, `set`, `.`; pre-existing, outside scope), Windows mode does not scan `-c` scripts behind a wrapper (by design).

## 6. Edge Cases and Regression Risks

Wrapper forms outside the grammar are refused with the `sh -c "…"` remedy, so an existing configuration using such a wrapper must be rewritten. Relative-path programs named like a wrapper are ordinary programs. The deferred builtin list is a candidate for a separate follow-up.

## 7. Pending Dependencies

None for this task. Not authorized and not done: integration into the development branch, tag, release (v1.0.4), installed-engine replacement, F2.7.2. The closed parent task `check-integrity-td-32-33` and its records are untouched.

## 8. Next Actions

Owner decision on integrating `fix/check-execution-integrity` (now including this correction), and separately on a v1.0.4 release and installed-engine replacement. Optional follow-up task: extend the builtin list.
