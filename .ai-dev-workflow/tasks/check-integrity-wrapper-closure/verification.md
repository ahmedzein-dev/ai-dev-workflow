# Verification: Close the wrapper-prefix false-pass path in check command validation

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 530 files: no findings. | `5f31622e1a` | 2026-12-08T10:45:59Z | claude-code |
| unit | passed | OK (skipped=7) | `5f31622e1a` | 2026-12-08T10:46:04Z | claude-code |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | check:unit; REFUSED cases of EC-1 in CommandSyntaxTest; reproduction accepted on d7f5a43 (before) and refused on the corrected tree (Behavioral checks) |
| AC-2 | Passed | check:unit; REFUSED cases of EC-2 (unsupported options, UNSUPPORTED_WRAPPERS, timeout durations, absolute-path wrappers) |
| AC-3 | Passed | check:unit; REFUSED cases of EC-3, EC-4, EC-5 (nested chains, builtins, missing command) |
| AC-4 | Passed | check:unit; ACCEPTED cases of EC-6 and FR-4, including relative-path programs |
| AC-5 | Passed | check:unit and check:privacy; ruff and mypy clean; public names, goldens and pins unchanged |
| AC-6 | Passed | manual: CI run 48043050805 on candidate 90234ac: 7 of 7 jobs passed (lint; ubuntu-24.04, macos-latest, windows-latest on Python 3.9 and 3.13) |
| AC-7 | Passed | manual: audit.md, three focused review rounds of the changed code; no open Critical or Important finding |
| EC-1 | Passed | check:unit; CommandSyntaxTest REFUSED/ACCEPTED lists |
| EC-2 | Passed | check:unit; CommandSyntaxTest REFUSED/ACCEPTED lists |
| EC-3 | Passed | check:unit; CommandSyntaxTest REFUSED/ACCEPTED lists |
| EC-4 | Passed | check:unit; CommandSyntaxTest REFUSED/ACCEPTED lists |
| EC-5 | Passed | check:unit; CommandSyntaxTest REFUSED/ACCEPTED lists |
| EC-6 | Passed | check:unit; CommandSyntaxTest REFUSED/ACCEPTED lists |
| DW-1 | Passed | manual: FR-1 to FR-6 implemented |
| DW-2 | Passed | manual: every EC row is Passed |
| DW-3 | Passed | check:unit and check:privacy passed on the current code |
| DW-4 | Passed | manual: ruff "All checks passed", mypy "no issues found in 57 source files" |
| DW-5 | Passed | manual: CI run 48043050805 on candidate 90234ac: 7 of 7 jobs passed (lint; ubuntu-24.04, macos-latest, windows-latest on Python 3.9 and 3.13) |
| DW-6 | Passed | manual: audit.md: no open Critical or Important finding |
| DW-7 | Passed | manual: CHANGELOG and docs/configuration.md name the supported wrapper forms |

## Behavioral checks

- **Reproduction before the change** (on `d7f5a43`): `env -u X sh -c exit 3`, `env -u X -u Y sh -c exit 3`, `env env sh -c exit 3`, `timeout 5 sh -c exit 3`, `nice -n 5 env -u X cd app` and `env -S 'sh -c exit' x` were all accepted by `command_problem`. On the corrected tree all are refused.
- **Review rounds** (read-only reproduction of each probe): round 1 found Critical false passes in wrappers that take their own argument (`flock f sh -c exit 3`), `timeout inf`, `env 1A=x`, plus an Important wrong refusal of `./script`; all fixed. Round 2 found one Critical introduced by that fix (path-qualified `/usr/bin/env sh -c exit 3` accepted); fixed by recognizing absolute-path wrappers. Round 3: no remaining false pass and no wrong refusal of a supported form.
- Supported forms still accepted: `env FOO=1 flutter test`, `env -i python3 -V`, `env -u X python3 -V`, `nice -n 5 flutter test`, `timeout 5 flutter test`, `env -u X sh -c 'a && b'`, `./script --foo`.

## Limitations

- Windows mode does not scan `-c` scripts behind a wrapper (the script rule is POSIX only; unchanged and by design).
- Shell builtins outside a wrapper chain that are not in the builtin list (`export`, `exit`, `source`, `set`, `.`) are not refused; this predates this task and is outside its approved scope.
- Relative-path programs named like a wrapper (`./env`) are ordinary programs and are not unwrapped.
- Wrapper forms outside the grammar fail closed; the remedy is `sh -c "…"`.
