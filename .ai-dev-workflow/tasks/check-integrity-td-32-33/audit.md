# Audit: Check execution integrity: shell syntax, analyzer fail-open, evidence references (TD-32, TD-33)

**Review independence:** subagent
**Reviewer:** Claude general-purpose subagent (fresh context; it received the commit range, the spec and plan paths and the review dimensions, not the implementer's conclusions, and could not modify the worktree), run in this session on 2026-12-08; the correctness fixes below were then re-read by a second fresh subagent (see the remediation log)
**Reviewed scope:** `git diff 3c7a12c..4c213d7` (56 files): `core/command.py`, `core/checks.py`, `core/gates.py`, `core/outcome.py`, `core/spec.py`, `api.py`, `cli/commands.py`, the four new test modules and fixtures, the approved spec and plan

## Dimensions

- **A. Specification compliance:** Met, with one audit-driven strengthening: FR-2 said an explicit shell's remaining words are not scanned; the review showed that this reproduces TD-32 behind a shell name (C1), so unquoted operators are now refused for explicit shells too. Quoted bodies (`sh -c "cd a && b"`) stay accepted as EC-4 requires.
- **B. Architecture compliance:** New leaf module `core/command.py` keeps the import-cycle test green; `resolve_executable` is now shared by validation and execution.
- **C. Code quality:** Minor items only (duplicate fingerprint computation, a re-export), deferred.
- **D. Security and privacy:** Scanner bypass C1 (fixed), batch-file resolution I3 (fixed), regex cost I1 (fixed), no secrets in messages (messages never echo the command; tested).
- **E. Edge cases:** Wrappers before builtins, ad-hoc commands, non-string commands: fixed. `$'..'` and Windows single quotes: documented, deferred.
- **F. Regression risk:** UXR-6 generation checks, approval hashes and `_matching_check` unchanged; public surface changes limited to those the spec lists.
- **G. Test adequacy:** New tests fail on the v1.0.3-modelled baseline (46 failures, see baseline-proof). Gaps found by the reviewer (shell-name bypass, wrappers, hostile long lines, non-string commands, ad-hoc builtins, a vacuous assertion) now have tests.
- **H. Scope compliance:** No unapproved feature added; the fixes are corrections inside the approved requirements.
- **I. Reliability and performance:** Quadratic regex cost on a long line bounded by a line-length limit.

## Project standards checklist

No project standards file is configured (`standards: []`); the PROJECT.md checklist items (no version bump, public-name pin, goldens, import-cycle test, ruff, mypy) are verified by the recorded `unit` check, ruff and mypy.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Critical | D | An explicit-shell first word switched the scanner off, so `sh run.sh && flutter test` recorded `passed` while only `run.sh` ran | core/command.py `command_problem` | Fixed | Unquoted operators are now refused for explicit shells; `$` and backtick inside double quotes are left to the inner shell. Tests: CommandSyntaxTest REFUSED/ACCEPTED additions |
| F-2 | Important | I | Quadratic regex time on long lines for the Flutter analyzer line pattern | core/checks.py `ANALYZER_RE` | Fixed | Lines over 2000 characters are not parsed (the verdict then fails closed); HostileOutputTest |
| F-3 | Important | E | A non-string `command` in config.json raised AttributeError in status, gates and outcome | core/gates.py `definition_problem` | Fixed | `command_problem` returns "The command must be a string."; test added |
| F-4 | Important | D | Windows `.bat` detection resolved the first word against the process cwd, not the repository as execution does | core/command.py `_batch_problem` | Fixed | Shared `resolve_executable(first, repo)`; callers pass the repository. Not changed: `, ; =` stay allowed in batch arguments (not injection; common in `-Dkey=value`). Verified by a POSIX test of the resolver; the Windows job covers real execution |
| F-5 | Important | D | Round 2: `sh -c cd app` and `sh -c exit 3` (an unquoted `-c` script) ran only the first word and passed | core/command.py | Fixed | A bare `-c` script followed by more words is refused; tests added |
| F-6 | Important | D | Round 2: double-quoted `$` or backtick accepted anywhere in an explicit-shell command, not only in the `-c` script | core/command.py | Fixed | The relaxation is scoped to the script word |
| F-7 | Important | D | Round 2: wrapper options that take a value (`env -u X cd`, `nice -n 5 cd`, `timeout 5 cd`) hid a builtin | core/command.py | Fixed | The first two non-option words behind a wrapper are checked; wrapper set extended (timeout, sudo, xargs, caffeinate, setsid, stdbuf, arch) |
| F-8 | Important | E | Round 2: falsy non-string commands (0, [], false, null) crashed `run`; `init --discover` crashed on non-string or blank commands | core/gates.py, api.py, core/setup.py, adapters/detect.py | Fixed | Presence of the key, not truthiness, is checked; discovery is tolerant |
| F-9 | Minor | E | Round 2: an oversized analyzer line could be skipped and a contradictory `No issues found!` accepted; the reason was confusing | core/checks.py | Fixed | An oversized line now fails closed with its own reason |
| F-10 | Minor | E | Round 2: Windows single-quoted PowerShell bodies refused (correct fail-closed; remedy text now names `cmd /c`); over-refusal of `$` behind a wrapper (fixed by finding the shell behind wrappers); worst-case regex cost under the 2000-character limit about 0.05 s per line; ad-hoc Windows `a&b` refused; backslash-newline harmless | core/command.py, core/checks.py | Deferred | Remedy text and wrapper over-refusal were fixed; the regex cost, ad-hoc Windows `a&b` and backslash-newline items are deferred. No false pass |
| F-11 | Minor | E | `env cd x`, `nice cd x`, `time cd x` accepted | core/command.py | Fixed | Wrapper words are skipped to the command word |
| F-12 | Minor | E | Unquoted `$'..'`, `$".."`, globs and `{a,b}` are passed literally | core/command.py | Deferred | Documented limit (FR-2); results seen were failures, not passes |
| F-13 | Minor | E | Ad-hoc `run <task> <name> -- cd app` skipped the scan | api.py `run_check` | Fixed | The scan now covers ad-hoc commands; test added |
| F-14 | Minor | E | `join_command` on Windows does not round-trip an argument with both a space and a double quote | core/command.py | Deferred | Edge case without a false pass; no refusal needed |
| F-15 | Minor | E | Extra `run -- …` arguments were not part of the analyzer options | api.py | Fixed | Options are read from command plus extra arguments |
| F-16 | Minor | E | Windows treats a single quote as an ordinary character (old non-POSIX mode grouped on it) | core/command.py | Deferred | A listed deliberate change (FR-3/CHANGELOG); the Windows job tests it |
| F-17 | Minor | G | A vacuous assertion (`.replace("&", "-")`) | tests/test_check_integrity.py | Fixed | Replaced by real assertions |
| F-18 | Minor | C | `reference_problems` recomputes the fingerprint | core/gates.py | Deferred | Performance only |

## Remediation log

- Reviewer reran the four new modules before reporting: all passed. Could not run `dart analyze` or `flutter analyze` (sandbox); the exit-code table was therefore verified by reading against the committed real-SDK fixtures (measured earlier on Dart 3.14.0 and Flutter 3.50.0).
- Round 2: a second fresh subagent re-reviewed the fixes (no Critical finding; four Important findings R1-R4, fixed with tests; Minor items listed). It could not exercise `.bat` resolution on macOS; the Windows jobs of the CI matrix cover real execution.
- Fixes for C1, I1, I2, I3, M1, M3, M5, M7 applied after commit `4c213d7`; ruff and mypy clean; `test_check_integrity` (27, 5 skipped), `test_analyzer_verdict`, `test_evidence_references`, `test_enumerated_conditions`, `test_docs` and `test_roadmap_data` pass. The full suite, `unit` and `privacy` and the CI matrix are re-run on the final candidate commit (recorded in report.md).
