# Implementation Plan: Check execution integrity: shell syntax, analyzer fail-open, evidence references (TD-32, TD-33)

> Spec: v1 · fd00b9f0
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Make a required check unable to pass unless the configured command is the command that ran, analyzer output is recognized, complete and consistent with its exit code, and an acceptance row can cite a check through a validated `check:<id>` reference (spec FR-1 to FR-21). The patch lands on the development branch only.

## 2. Current Behavior

`execute()` in `skills/ai-dev-workflow/scripts/aidw/core/checks.py` tokenizes with `shlex.split(posix=(os.name != "nt"))`, resolves the first word with `shutil.which` and runs argv without a shell, so `cd app && flutter test` runs `/usr/bin/cd` on macOS and passes. `run_check` in `skills/ai-dev-workflow/scripts/aidw/api.py` records `passed` when the exit code is 0; for `parser: dart-analyzer` it treats any parsed issue or the text "no issues found" as recognized output, ignores the exit code once recognized, and `ANALYZER_RE` parses only the Flutter line order without spaces in paths. `check_freshness` and `_matching_check` in `skills/ai-dev-workflow/scripts/aidw/core/gates.py` compare a definition digest, so an old `passed` result stays fresh for an invalid definition. `parse_matrix` in `skills/ai-dev-workflow/scripts/aidw/records/parsers.py` checks only a status word per row. `judgment_flags` in `skills/ai-dev-workflow/scripts/aidw/core/spec.py` has no detector for enumerated conditions, and `doc.items` in `skills/ai-dev-workflow/scripts/aidw/records/markdown.py` keeps only the first line of a requirement. Evidence: `adoption-investigation/INVESTIGATION_REPORT.md`, the repro fixtures, `analyzer-probe/out` and `out2`, and `reverify-bundle2/REVERIFICATION.md`.

## 3. Proposed Solution

Add small pure functions to the existing `core/checks.py`, then call them from the places that already decide a check's fate. `split_command(command, windows)` becomes the only tokenizer and is used by both `command_problem` and `execute()`, which removes the validate-versus-run mismatch (FR-21). `command_problem` is a quote-aware refusal scan that follows the shell-syntax list of FR-1 and the explicit-shell allowance of FR-2. `analyzer_verdict(output, exit_code, fail_on, command)` follows the existing `parse_analyzer` and returns accepted or a reason; the existing severity code in `run_check` then runs unchanged on accepted output. Evidence references are parsed in `records/parsers.py` and validated next to `_verified` in `core/gates.py` and in `core/outcome.py`, using the existing freshness lookup, so the revision, fingerprint and approval-pair rules of UXR-6 decide currency. The detector is one more branch in `judgment_flags`, reading document lines after the item line. No new package, module, schema, CLI command or dependency is introduced; each structure follows the neighbouring function it extends.

## 4. Affected Areas

- `skills/ai-dev-workflow/scripts/aidw/core/checks.py`: `split_command`, `command_problem`, `execute`, `analyzer_verdict`, `parse_analyzer`, `failure_kind`.
- `skills/ai-dev-workflow/scripts/aidw/api.py`: `run_check`, the init and config paths that validate commands, the `check` records report.
- `skills/ai-dev-workflow/scripts/aidw/core/setup.py` and `skills/ai-dev-workflow/scripts/aidw/adapters/detect.py`: command validation at configuration time.
- `skills/ai-dev-workflow/scripts/aidw/core/gates.py`, `skills/ai-dev-workflow/scripts/aidw/core/outcome.py`, `skills/ai-dev-workflow/scripts/aidw/records/parsers.py`: invalid-definition state, reference parsing and validation, unvalidated-row note.
- `skills/ai-dev-workflow/scripts/aidw/core/spec.py` and `skills/ai-dev-workflow/scripts/aidw/records/markdown.py`: the `enumerated-conditions` detector.
- `skills/ai-dev-workflow/scripts/aidw/cli/` printing of `failure_kind` and the check table in `verification.md`.
- New tests `tests/test_check_integrity.py`, `tests/test_analyzer_verdict.py`, `tests/test_evidence_references.py`, fixtures `tests/fixtures/analyzer/` and `tests/fixtures/spec/`.
- Documentation and records: `docs/configuration.md`, `docs/usage.md`, `docs/security.md`, `docs/templates-and-rules.md`, `skills/ai-dev-workflow/references/testing-and-fixing.md` and the references that describe the acceptance matrix, `CHANGELOG.md`, `docs/roadmap/TECHNICAL_DEBT.md`, `docs/roadmap/phases/PHASE_02.md`, `docs/roadmap/phases/PHASE_05.md`, `docs/roadmap/roadmap-data.js` and its test, `docs/roadmap/HANDOVER.md` (already updated with the approval-readiness policy).
- Not touched: the approval, snapshot and hash code, `core/evidence.py` revision and archive functions, `store/`, `infra/secrets.py`, the installed engine, FlutterOps.

## 5. Implementation Steps

- **S1:** Core primitives in `core/checks.py`: `split_command` (POSIX and Windows modes), `command_problem` with the explicit-shell allowance and the `.bat` and `.cmd` argument rule, `execute()` switched to `split_command`, distinct not-found and not-executable messages, and `failure_kind` and `hint` derivation (FR-1, FR-2, FR-5, FR-6, FR-7, FR-21; EC-1, EC-3 to EC-8, EC-19, EC-20, EC-24); tests in `tests/test_check_integrity.py`.
- **S2:** Enforcement points: `run_check` refuses before any process starts, `init --config`, `--add-check` and `--update` refuse, the `check` report lists invalid definitions, `check_freshness` gains the `invalid` state for required and resulted optional checks, `_verified` and `compute_outcome` report it and cap the outcome, stored entries untouched (FR-3, FR-4; EC-1, EC-2, EC-17; AC-1, AC-2).
- **S3:** Analyzer: `analyzer_verdict` with both line orders, spaced paths, summary parsing, run-cut-short handling, option detection and the expected-exit table; `run_check` and `--baseline` call it before the existing severity code; fixtures and manifest from the probe outputs; optional live test behind `AIDW_LIVE_ANALYZER=1` (FR-8, FR-9, FR-10; EC-9 to EC-13, EC-21 to EC-23; AC-5 to AC-7, AC-17).
- **S4:** Evidence references: `check:<id>` token parser, validation of each reference against required, valid-definition, current full-invocation `passed` evidence, gate and outcome enforcement for Passed rows only, the unvalidated-evidence note, instruction text requiring `check:<id>` for new check-backed rows, and the documented semantic limit (FR-11 to FR-14; EC-14 to EC-16, EC-26; AC-9, AC-10, AC-16).
- **S5:** Detector: `enumerated-conditions` in `judgment_flags` reading continuation lines, the verbatim FlutterOps FR-50 fixture with negative fixtures, example rules and documentation including the `FR` verification-id guidance and the detector limits (FR-15; EC-18, EC-25; AC-11).
- **S6:** Records and documentation: TD-32 and TD-33, roadmap acceptance text in PHASE_05 (F5.6.1 release-gate completeness scenario), PHASE_02 (F2.5.1, F2.5.2, F2.5.3 deferral, F2.6.3, F5.3.2) and `roadmap-data.js` with the 239 and 64 counts unchanged, changelog under Unreleased, user documentation, and the Bundle 2 reverification and bounded historical scan recorded as separate evidence (FR-16, FR-19, FR-20; AC-14).
- **S7:** Baseline comparison and local verification: run the three new test modules against an export of `3c7a12c` and record that each confirmed false-pass case fails there, then run them on the fixed tree, then the full suite, goldens, `tools/prepublish_check.py`, `tools/check_version_consistency.py`, ruff, mypy and the roadmap data test; confirm the UXR-6 tests and public-name pin pass unchanged (FR-17, FR-18; AC-12, AC-13).
- **S8:** Cross-platform CI: with the owner's separate authorization to push the branch `fix/check-execution-integrity` (not `main`, no tag, no release), run `.github/workflows/tests.yml` on ubuntu, macOS and windows-latest with Python 3.9 and 3.13, and record the Windows execution results of FR-21; if the runner cannot verify the unquoted path form, restrict the Windows syntax to the quoted form and update spec-aligned documentation and tests (FR-21; EC-7, EC-24; AC-15).
- **S9:** Independent review: a separate-context reviewer, which is not the implementing agent, reviews the correctness and security changes (scanner bypass, batch-file arguments, verdict fail-open, reference validation, gate ordering, UXR-6 preservation); Critical and Important findings are fixed and rechecked (Done-when review item).
- **S10:** Closure: record the final evidence, the acceptance matrix with `check:<id>` references, the audit and the report, then close; no tag, release, installed-engine replacement or F2.7.2 integration is performed (FR-20; AC-14).

## 6. Important Technical Decisions

- One tokenizer for validation and execution, instead of a scanner that assumes the tokenizer's behavior; this fixes the Windows mismatch found in review and changes Windows tokenization only. Rejected: keep `shlex.split(posix=False)` and scan separately.
- Refuse shell syntax instead of adding an implicit shell or a `shell:` field; rejected because it changes the trust model and hides what runs.
- Analyzer exit-code acceptance is a table derived from 47 real runs rather than "any non-zero when issues exist"; unverified SDK versions fail closed.
- `failure_kind` is a non-gating field; reclassifying failures as `blocked` is rejected because `blocked` caps the outcome lower than `failed` and would loosen the gate.
- References use only the `check:<id>` token; rejected: interpreting backticked identifiers, which guesses.

**Consequential decisions:** The three choices that change user-visible behavior are refusing shell-syntax definitions until rewritten with an explicit shell, failing analyzer output whose exit code its diagnostics do not explain, and replacing the Windows tokenizer; each is covered by a changelog entry, an actionable message and a test, and none touches stored task records.

**Diagrams:** Not applicable — the change adds functions to existing modules and no new component, state machine or data flow that a diagram would clarify beyond the step list above.

## 7. Edge Cases

Each EC is owned by the step in section 5 that names it, and tests are written with the step. Technical failure scenarios: a command that passes the scanner but fails to start returns the FR-6 message and records `blocked`; a task whose state changes during a run keeps the existing "no result recorded" behavior; an analyzer run cut short by a signal or timeout never records `passed` or a baseline; a reference to a check that was edited after its run is stale through the existing definition digest; a closed task is never re-evaluated.

## 8. Testing Plan

- AC-1, AC-2, AC-3, AC-4, AC-8 by `tests/test_check_integrity.py`, including the end-to-end lifecycle of reproduction case A2 and the scanner table for POSIX and, through `windows=True`, Windows mode.
- AC-5, AC-6, AC-7, AC-17 by `tests/test_analyzer_verdict.py` over the stored real outputs, synthetic inconsistent outputs, unexpected exit codes, signal termination and baseline capture; the live test runs only with `AIDW_LIVE_ANALYZER=1`.
- AC-9, AC-10, AC-16 by `tests/test_evidence_references.py`: unknown, optional, failed, stale, supplemental-only, preexisting, blocked and invalid-definition references, malformed tokens, omission, legitimate manual evidence and legacy rows.
- AC-11 by detector tests on the FlutterOps FR-50 fixture and negative fixtures.
- AC-12 by running the three modules against an export of `3c7a12c` (they must fail on the confirmed false passes) and on the fixed tree (they must pass); the two results are recorded in `verification.md`.
- AC-13 by the existing suite, goldens, `unit` and `privacy` checks, version consistency, ruff, mypy and the roadmap data test.
- AC-14 by reading the finished records; AC-15 by the Windows runner job of S8, which starts real `.cmd` and `.exe` files and a refused unsafe batch argument with a sentinel file.

**Validation strategy:** Verification is layered: new regression tests that fail on the original baseline and pass on the fix, the unchanged existing suite and goldens as the UXR-6 preservation proof, controlled real-SDK outputs as fixtures, real process execution on the Windows runner for Windows semantics, and a separate-context review before closure; no result from a POSIX host is offered as proof of Windows execution.

## 9. Risks and Dependencies

- Security: the scanner is a deny list, so a bypass would reopen TD-32; mitigated by tokenizing identically to execution, the `.bat` argument rule, table-driven tests for every construct and the independent review. Messages never contain command text.
- Compatibility: existing configurations with shell syntax now fail with a clear message, and the Windows tokenization change is listed in the changelog.
- Shared code: gates and outcome are shared with UXR-6; new checks only add problems after the existing ones and do not alter `matrix_context` inputs, and the existing UXR-6 tests must pass unchanged.
- Dependencies: S8 needs the owner's separate authorization to push the branch for CI; Dart and Flutter SDKs exist only locally, so CI uses stored outputs and the live test is optional; publishing, installed-engine replacement and F2.7.2 stay unauthorized.

**Design analysis:** The design extends three existing seams without new layers: the check execution function, the single analyzer branch in `run_check`, and the gate and outcome evidence readers. Validation and execution share one tokenizer so they cannot disagree, the verdict is a pure function of output, exit code and command text so it is deterministic and testable from stored fixtures, and references reuse the existing freshness lookup so currency rules stay in one place.

**Capacity analysis:** Not applicable — validation is one linear scan of a command string and the verdict one pass over captured output that the engine already holds, with no new process, file or stored data.

**Failure analysis:** Each failure direction is closed: an unrecognized, partial or contradictory analyzer result records `failed`, a signal or timeout never passes, an unparsable or unknown reference blocks the gate instead of being ignored, an invalid definition invalidates old results at the gate without rewriting them, and an unverified Windows form is refused rather than guessed. The remaining false-negative risk is a legitimate command or SDK variant refused, which costs a configuration edit or a fixture, not a false pass.

**Security review:** The change reduces the attack surface of check execution: no implicit shell is added, shell metacharacters, builtins and variable or command substitution are refused before any process starts, `.bat` and `.cmd` arguments with `cmd.exe` metacharacters are refused, messages never echo arguments, evidence references cannot be satisfied by optional or supplemental results, and approval, snapshot, lock and secret-scanning code is not modified. Explicit shells and executable contents remain trust decisions of the project owner, as `docs/security.md` already states.

## 10. Expected Result

A shell-syntax or builtin-led check definition is refused with an actionable message and can no longer pass or satisfy a gate through an old result; analyzer checks record `passed` only for recognized, complete, exit-code-consistent output and keep every severity policy; `check:<id>` references are validated against current required evidence while legacy and manual evidence stay accepted and labelled unvalidated; the opt-in detector flags enumerated release conditions; Windows validation and execution agree and are proven on the Windows runner; TD-32 and TD-33, the roadmap acceptance text and the Bundle 2 reverification are recorded with the Practical MVP at 64 and the master roadmap at 239 unchanged.
