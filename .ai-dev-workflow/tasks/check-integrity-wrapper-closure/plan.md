# Implementation Plan: Close the wrapper-prefix false-pass path in check command validation

> Spec: v1 · e71ec6be
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Replace the positional guessing of wrapper options in `command_problem` with a deterministic wrapper grammar, so a wrapper can no longer hide an explicit shell or a builtin, and refuse every unsupported wrapper form (FR-1 to FR-6).

## 2. Current Behavior

`core/command.py` (`_command_index`, `_wrapped_builtin`, as of `d7f5a43`) skips dash-options and takes or inspects the following words by position. Reproduced on `d7f5a43`: `env -u X sh -c exit 3`, `env -u X -u Y sh -c exit 3`, `env env sh -c exit 3`, `timeout 5 sh -c exit 3`, `nice -n 5 env -u X cd app` and `env -S 'sh -c exit' x` are accepted, and the first records `passed` after running only `exit`.

## 3. Proposed Solution

Apply the existing, already reviewed patch (`wrapper-fix.patch`, which touches `core/command.py` and `tests/test_check_integrity.py` only): one function `_unwrap(tokens)` returns the index of the word the chain starts or a refusal reason. It consumes only `env [-i] [-u NAME] [NAME=value]...`, `nice [-n N]` and `timeout DURATION`; every other dash-option, a wrapper with no command, or an assignment after a non-`env` wrapper is refused. `command_problem` then treats that word like a first word (explicit-shell scan and `-c` script rule, builtin refusal). `_command_index` and `_wrapped_builtin` are removed. The function follows the existing deterministic scan style of `command_problem`; no new class, layer or module.

## 4. Affected Areas

- `skills/ai-dev-workflow/scripts/aidw/core/command.py`
- `tests/test_check_integrity.py`
- `CHANGELOG.md` and `docs/configuration.md` (one sentence each naming the supported wrapper forms)
- Task records of this task. Unchanged: the closed parent task, UXR-6 code, analyzer code, public names, goldens.

## 5. Implementation Steps

- **S1:** Apply `_unwrap` and the `command_problem` wiring in `core/command.py` (FR-1, FR-2, FR-3; EC-1 to EC-5).
- **S2:** Add the regression cases to `CommandSyntaxTest` REFUSED and ACCEPTED lists, including `env -u X sh -c exit 3`, and run the reproduction against `d7f5a43` to show it was accepted there (FR-4, FR-5; AC-1 to AC-4).
- **S3:** Changelog and documentation sentences naming the supported wrapper forms (FR-6).
- **S4:** Local verification: ruff, mypy, full suite, `unit` and `privacy` through the engine, public-name pin and goldens unchanged (AC-5).
- **S5:** Commit and push to the two existing branches only (`fix/check-execution-integrity`, `phase-1/check-execution-integrity-ci-candidate`), run CI on that exact commit (AC-6).
- **S6:** Independent review limited to the changed code and tests, fix any Critical or Important finding, rerun checks and CI on the final commit (AC-7); close the task with the report.

## 6. Important Technical Decisions

Alternatives: keep guessing (rejected: it is the bug), model every wrapper option (rejected: platform-specific and still guesswork), refuse all wrappers (rejected: breaks `env FOO=1 flutter test`). Chosen: a fixed grammar with fail-closed refusal.

**Consequential decisions:** One user-visible change: a wrapper form outside the grammar is refused with the usual remedy (`sh -c "…"`). Accepted by the owner's instruction to reject ambiguous or unsupported wrapper syntax safely.

**Diagrams:** Not applicable — one function in an existing module and no new component, state or data flow.

## 7. Edge Cases

EC-1 and EC-3 are handled by consuming `-u NAME` pairs and following nested wrappers to the final word; EC-2 and EC-5 by refusing unsupported options and a missing command; EC-4 by the builtin check on the final word; EC-6 by the accepted grammar forms.

## 8. Testing Plan

Focused cases in `tests/test_check_integrity.py` for AC-1 to AC-4 (the existing 27-test module extended); the full suite, goldens and pins for AC-5; the `unit` and `privacy` checks; the CI matrix on the exact commit for AC-6; an independent review of the diff for AC-7.

**Validation strategy:** The reproduction is shown accepted on `d7f5a43` and refused on the corrected tree; the existing REFUSED and ACCEPTED lists guard against regressions in both directions; CI adds Windows and Python 3.9 coverage; the review is limited to the changed code.

## 9. Risks and Dependencies

Over-refusal of a legitimate wrapper form is the only risk and it fails closed with a remedy message. No external dependency. Pushing is limited to the two existing branches authorized by the owner; no PR, tag, release, integration or installed-engine change.

**Design analysis:** The design extends one function in the existing validation module and removes two helpers; it adds no layer and keeps `core/command.py` a leaf, so the import-cycle rule holds. Alternatives are in section 6.

**Capacity analysis:** Not applicable — validation is one linear pass over a short command string and starts no process.

**Failure analysis:** Every failure direction is closed: an unknown option, a missing command or an unparsable chain is refused, never accepted by position. A legitimate but unsupported wrapper form is refused with the `sh -c` remedy.

**Security review:** The change removes a false-pass path: a wrapper can no longer hide an explicit shell or a builtin. Messages never contain command text, no shell is introduced, and nothing is read or written beyond the command string.

## 10. Expected Result

`env -u X sh -c exit 3` and the other confirmed bypasses are refused, supported wrapper forms still run as written, and the corrected candidate passes the suite and CI.
