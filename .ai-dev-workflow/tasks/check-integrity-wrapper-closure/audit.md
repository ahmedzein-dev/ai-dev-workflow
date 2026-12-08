# Audit: Close the wrapper-prefix false-pass path in check command validation

**Review independence:** subagent
**Reviewer:** Claude general-purpose subagent in fresh context (it received only the commit range, the purpose and the probing instructions, could not modify the worktree, and re-probed each fix read-only)
**Reviewed scope:** only the changed code: `core/command.py` (`_unwrap`, `_is_wrapper`, `command_problem` wiring) and `tests/test_check_integrity.py`, commit range `0a662a4..90234ac`, plus the approved spec and plan

## Dimensions

- **A. Specification compliance:** Met. The grammar and refusals of FR-1 to FR-3 hold after three review rounds.
- **B. Architecture compliance:** One function added, two removed, in the existing leaf module; the import-cycle rule holds.
- **C. Code quality:** One compact grammar function; the wrapper sets are explicit constants.
- **D. Security and privacy:** Three false-pass paths found by the review (positional-argument wrappers, odd durations and assignment names, absolute-path wrappers) are fixed; messages never echo the command.
- **E. Edge cases:** Nested chains, absolute and relative paths, case and extensions probed; no crash on any input.
- **F. Regression risk:** Supported forms stay accepted; relative-path programs named like a wrapper stay ordinary programs.
- **G. Test adequacy:** Every refused and accepted form found by the review has a regression case.
- **H. Scope compliance:** Only wrapper handling changed; out-of-scope observations are listed as Deferred.
- **I. Reliability and performance:** One linear pass over the tokens.

## Project standards checklist

No project standards file is configured; the recorded `unit` and `privacy` checks, ruff, mypy, the public-name pin and the goldens cover the PROJECT.md checklist.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Critical | D | Wrappers that take their own positional argument (`flock f sh -c exit 3`, `chroot`, `taskset`, `script`, `ionice`, `chrt`, `doas`, `watch`, `unbuffer`) were treated as bare, so the shell behind them was never examined | core/command.py | Fixed | Now refused as unsupported wrappers; also `builtin` and `eval`; tests added |
| F-2 | Critical | D | `timeout` durations outside the regex (`inf`, `1e1`, `.5`) were taken as the command | core/command.py | Fixed | Refused as an unsupported duration |
| F-3 | Critical | D | An `env` word with a name outside the assignment pattern (`1A=x`, `A-B=1`) was taken as the command | core/command.py | Fixed | Any `env` word containing `=` is an assignment |
| F-4 | Important | E | A project script named like a wrapper (`./script`, `scripts/watch`) was refused | core/command.py | Fixed | Wrapper words match only bare or absolute-path forms |
| F-5 | Critical | D | Introduced by F-4's first fix: path-qualified wrappers (`/usr/bin/env sh -c exit 3`) were no longer unwrapped | core/command.py | Fixed | Absolute-path wrappers are wrappers again; relative paths are ordinary programs. Re-probed: no remaining false pass |
| F-6 | Minor | E | Shell builtins outside a wrapper chain (`export`, `exit`, `source`, `set`, `.`) are not in the builtin list although the documentation names `export` | core/command.py `SHELL_BUILTINS` | Deferred | Pre-existing and outside this task's approved scope; candidate for a follow-up |
| F-7 | Minor | E | Windows mode does not scan `-c` scripts behind a wrapper; `caffeinate`, `stdbuf` and `arch` accept no options | core/command.py | Deferred | By design (documented); fails closed for options |
| F-8 | Minor | C | `nohup` listed twice in a set literal | core/command.py | Fixed | Removed with the set rewrite |

## Remediation log

- The reproduction `env -u X sh -c exit 3` was accepted on `d7f5a43` and is refused from the first corrected commit `a4450a8`.
- Round 1 (`a4450a8`): F-1, F-2, F-3, F-4 fixed in `d5b32bf`; round 2: F-5 (introduced by that fix) fixed in `90234ac`; round 3: no remaining false pass and no wrong refusal.
- Checks re-run on `90234ac`: `unit` (432 tests, 7 skipped) and `privacy` passed through the engine; ruff and mypy clean; CI 7 of 7.
