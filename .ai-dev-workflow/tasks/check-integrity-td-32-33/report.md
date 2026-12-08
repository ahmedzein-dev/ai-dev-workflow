# Final Report: Check execution integrity: shell syntax, analyzer fail-open, evidence references (TD-32, TD-33)

## 1. Overall Status

**Status:** Completed with Limitations

The engine allows Completed. The report states Completed with Limitations because three limits remain real and are listed in section 6: the analyzer exit-code table is measured on one SDK pair, the second-round review fixes were verified by tests and CI rather than by a third independent review, and the tokenizer covers the documented syntax only.

Candidate: commit `d7f5a43981532e1181baa0f3ddc2bee29f6d8a99` on branch `fix/check-execution-integrity` (baseline `3c7a12c`). Source fingerprint of the recorded `unit` and `privacy` results (`code_fingerprint`): `50a5260ac87d69845017ee31d3d298ca8054957f16fdd9100190ce7afe708001`. The task records are committed after this candidate and do not change the source.

## 2. What Was Implemented

- **TD-32.** New leaf module `core/command.py`: one tokenizer for validation and execution (POSIX `shlex`; a Windows mode that keeps backslashes), refusal of shell syntax, shell builtins (also behind wrapper words), a leading `NAME=value`, unquoted operators even after an explicit shell, an unquoted `sh -c` script, and `.bat`/`.cmd` arguments with cmd.exe metacharacters. Enforced at `init`, `check`, `run` (including ad-hoc commands) and in the gates; an old `passed` result of a now-invalid definition is `invalid` and cannot satisfy a gate.
- **TD-33.** `analyzer_verdict`: accepts `dart-analyzer` output only when it is recognized (both line orders, paths with spaces), has a summary line, its count matches the parsed lines, and the exit code matches the table measured on Dart 3.14.0 and Flutter 3.50.0 (47 runs). Signals, timeouts, missing exit codes and oversized lines fail closed; `--baseline` records nothing from unaccepted output.
- Non-gating `failure_kind` (`exit-nonzero`, `not-executable-or-not-found`, `signal`, `timeout`, `could-not-start`) and an environment-restriction hint.
- Evidence references: only the explicit `check:<id>` token is interpreted; it must name a configured required check with a fresh full-invocation pass. Legacy and manual rows stay accepted and `outcome` lists them as not mechanically verified.
- `enumerated-conditions` detector (verified on the verbatim FlutterOps FR-50 text: nine conditions).
- Records: TD-32 and TD-33 in `TECHNICAL_DEBT.md`; roadmap acceptance text for F5.6.1, F2.5.3, F2.5.1, F2.5.2, F2.6.3 and F5.3.2 (no new feature IDs; counts stay 239 and 64); CHANGELOG under Unreleased; documentation; the permanent Approval Readiness policy in HANDOVER.md. Version strings stay 1.0.3.

## 3. Specification Compliance

All 17 AC and 26 EC rows and the seven Done-when items are Passed (see verification.md). Deviations from the approved spec and plan, all disclosed:

- **FR-2 strengthened by the audit.** The spec said an explicit shell's remaining words are not scanned. The review showed that this reproduces TD-32 behind a shell name (`sh run.sh && flutter test` passed while running only `run.sh`), so unquoted operators are refused for explicit shells too; quoted bodies stay accepted (EC-4).
- **AC-7 wording conflict.** Existing analyzer test fixtures had no summary line; their fake outputs gained `N issues found.` / `No issues found!` lines. No assertion changed. `tests/golden/outcome.txt` gained the spec-listed note.
- **`tests/test_version_consistency.py` setup** copies the changelog with an empty Unreleased section, because the release gate (correctly) refuses a changelog with Unreleased entries. No assertion changed.
- **New module `core/command.py`** (the plan said core files) because a lazy import from the gates tripped the import-cycle test.
- **`execute` resolves repo-relative `./x`** (and reports "exists but is not executable" separately); on `--baseline` an execution error now raises and records nothing.
- **CI trigger.** The workflow does not run on `fix/**` branches. The same commit was also pushed to `phase-1/check-execution-integrity-ci-candidate` (the project's earlier candidates used that naming) to run the matrix. No pull request was opened.
- **S10** was marked done before TESTING because the engine requires every step done first; the closing records were written afterwards.

## 4. Testing Results

- **Local, on the final code:** `unit` passed (432 tests, 7 skipped) and `privacy` passed (521 files), recorded by the engine; ruff and mypy clean (57 files); version consistency, pre-publish scan and the roadmap data test pass. Goldens and the public-name and signature pins are unchanged except the spec-listed outcome note. UXR-6 tests pass.
- **CI on the exact candidate `d7f5a43`** (run 48037296343): 7 of 7 jobs passed: lint, ubuntu-24.04, macos-latest and windows-latest, each on Python 3.9 and 3.13. On Windows the real-process tests passed (unquoted `.cmd` path, quoted path with a space, safe `.cmd` argument, unsafe-argument refusal with nothing started, `cmd /c`, quoted `.exe`). An earlier candidate (`3ff919e`) failed one Windows job because of a test of mine that assumed an extensionless file is executable on Windows; the test was corrected and the final commit passed.
- **Regression tests detect the original behavior (AC-12).** On an export of `3c7a12c` with shims modelling v1.0.3, the new test modules produced 46 classified failures (35 AssertionError, 4 KeyError, 1 IndexError, 6 unsupported-detector) and no ImportError or AttributeError (`baseline-proof/`). The earlier one-off full-suite flake (`test_delayed_check_does_not_overwrite_intervening_state`) did not recur in three full runs.
- **Bundle 2 reverification and bounded historical scan** are recorded separately in verification.md: the final code `5c1adb78…` gives `flutter analyze` exit 0 "No issues found!" and `flutter test` exit 0 with 524 tests (Flutter 3.50.0, Dart 3.14.0). The scan found 34 silent passes and 11 `analyze` results recorded `passed` with exit 1, within the inspected records only.

## 5. Code Audit

Two independent subagent review rounds (details and dispositions in audit.md). Round 1: one Critical (explicit-shell bypass), three Important (regex cost, non-string command crash, `.bat` resolution). Round 2: no Critical, four Important (unquoted `-c` script, quoted `$` outside the script, wrapper options that take values, falsy non-string commands). All Critical and Important findings are Fixed with regression tests and re-run on CI. Deferred Minor items: `$'..'` forms and globs (documented limit), `join_command` on Windows for an argument with a space and a quote, Windows single quote as an ordinary character (deliberate, listed), duplicate fingerprint computation, worst-case regex cost under the line limit (about 0.05 s per 2000-character line), ad-hoc Windows `a&b`.

## 6. Edge Cases and Regression Risks

- The analyzer exit-code table was measured only on Dart 3.14.0 and Flutter 3.50.0 in the human format; other SDK versions or `--format=machine` fail closed ("no summary line") and need a report to extend the table.
- The second-round fixes were not re-reviewed by a third independent pass; they are covered by regression tests, the local suite and CI.
- The tokenizer covers the documented syntax: no globbing, `$'..'`, or environment-prefix modelling, and cmd.exe parsing only for the batch-argument rule. Wrapper detection checks the first two non-option words behind a fixed wrapper set.
- `check:<id>` validation proves that a fresh required check passed, not that it proves the criterion; unreferenced rows are not mechanically verified.
- The 11 historical exit-1 analyzer passes and 34 silent passes cannot be re-evaluated or repaired; they are reported only.
- Commands that legitimately contained shell operators in a configured check now stop being accepted: existing configurations may need `sh -c '…'` (the message names the remedy).

## 7. Pending Dependencies

None for this task. Not authorized by this instruction and not done: tag, release (v1.0.4), replacing the installed engine, integration into the development branch, and F2.7.2 integration.

## 8. Next Actions

- Owner decision: authorize integration of `fix/check-execution-integrity` into the development branch and, separately, a v1.0.4 release and installed-engine replacement.
- After integration, the two CI-candidate and fix branches on GitHub can be cleaned up; the branch `phase-1/check-execution-integrity-ci-candidate` exists only to trigger CI.
