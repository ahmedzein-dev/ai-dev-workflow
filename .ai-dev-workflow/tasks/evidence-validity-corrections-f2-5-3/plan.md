# Implementation Plan: F2.5.3 acceptance corrections and verification efficiency

> Spec: v1 · f9ab8b22 (sha256 f9ab8b224967fef0dcff75ce924cc813896fdb34a1c62970135e0d95dde0d90a)
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Correct the five owner-mandated gaps of F2.5.3 (F-9 snapshot memoization, F-10 scope removal, F-13 scope approval bound to the command, F-14 supplemental results in shared-run validation, AC-18 guard-removal coverage), explain and detect the empty check table of the closure, warn early about a too-short timeout, and measure how far full-suite executions can be reduced without weakening required evidence. All lifecycle operations of this task run on a pinned export of the candidate engine (`git archive` of the current commit), never the installed 1.0.4 engine.

## 2. Current Behavior

- `infra/evalmemo.py` memoizes values inside `read_only_evaluation`, but `gitutil.code_snapshot` runs `git ls-files` and hashes the worktree on every call, so one `status` or hook invocation can take the snapshot more than once (F-9). Inspected: `infra/gitutil.py`, `infra/evalmemo.py`, `core/eval_context.py`, `core/gates.py` (`freshness_with`).
- `api._declare_scopes` and `_split_declaration` refuse an empty value, so a declaration can only be replaced, never removed (F-10).
- `gates.approved_declaration` compares the approval record's `digest` (check id and declaration) only. A command change keeps the narrowed scope (F-13). Records carry no command digest.
- `api._shared_context` captures `latest` from non-supplemental results only; a supplemental result recorded after capture is not noticed (F-14).
- `tests/test_evidence_mutations.py` has seven guard-removal checks; the environment-difference, mode, once-only and row-downgrade guards are covered only through other tests, and the scope check patches the whole `_scope_verdict` (AC-18).
- The closed task's closure ran on engine 1.0.4, which resets the table to a placeholder on a definition-change cycle and keeps the results (reproduced with `repro_closure.py`); the candidate rebuilds it (`core/checks.py` `write_check_block`).
- `run_check` takes `timeout_s` from the configuration; no evidence is consulted before a run starts. State holds `duration_s` for 102 `unit` results.
- `tools/measure_evidence_scenarios.py` has SC-1 to SC-5.

## 3. Proposed Solution

No new subsystem. Each correction is a small change in the module that already owns the behavior.
1. **F-9:** a new helper `snapshot_for(repo)` in `infra/evalmemo.py` (namespace "snapshot") returns `code_snapshot(repo)` computed once per read-only evaluation, as a copy; the existing callers in `core/gates.py`, `core/eval_context.py` and `api.py` that run in read-only entry points use it. Mutating boundaries keep calling `code_snapshot` directly and `invalidate()` still ends the memo. Pinned signatures do not change.
2. **F-10:** `_split_declaration` accepts `ID=` (empty value) as a removal for `--depends-on`, `--toolchain` and `--env`. A new function `_remove_scopes` in `api.py` implements it: an empty `--depends-on` deletes the declaration keys and the approval record, with no owner words when the declaration lists files only and a required `--evidence` (owner's exact words, same limits and secret scan) when it also lists `toolchain` or `env`, the refusal naming the dependencies that would be dropped; an empty `--toolchain` or `--env` removes that input, needs `--evidence` and writes a new approval record. The refusal text of the pinned "Nothing to change" message is unchanged. The result message states the scope now in force.
3. **F-13:** a new pure function `scope_core.command_digest(check)` hashes the tokenized command (`shlex`-style split as the project tokenizer already does for checks) and nothing else. New records store `command_digest`; `approved_declaration` honors a declaration only when `digest` and `command_digest` both match. A record without `command_digest` returns "(None, 'the approval predates command binding; re-approve with --evidence')", is never rewritten by the engine, and re-approval records the binding. Trust (`trust` command and store) is not read or written by this code.
4. **F-14:** `_shared_context` captures the latest result of the check in the participant of any kind (full, supplemental, blocked, not applicable); the participant comparison is unchanged, so a newer result excludes it with the existing reason wording naming the result.
5. **AC-18:** each unprotected guard is moved unchanged into a small named function (for example `gates.mode_allows`, `gates.environment_differs`, `evidence.once_only`, `rows.downgrade_needed`) and one guard-removal test per guard is added to `tests/test_evidence_mutations.py` that patches only that function; the scope-guard test is changed to patch the identity comparison alone.
6. **Closure discrepancy:** `api.check` gains a read-only `table_problems(repo, state)` (new function in `core/checks.py`) that compares the rows of `verification.md`'s check table with the results fresh now and names missing, stale or superseded ids; the CLI prints it as a warning. A regression reproduces the placeholder-with-fresh-results state, and a second regression drives a definition-change FIXING and TESTING cycle through supported operations and asserts the rebuilt table. The procedure change (pinned export) is written into the report and the contributor documentation.
7. **Timeout advisory:** new `core/checks.py` function `timeout_advice(repo, check)` reads `duration_s` of the newest five comparable results (same check id, same `command_digest` from S2, full executions only, never supplemental or targeted; blocked-by-timeout counts as at least its timeout) from at most the 20 most recently modified task state files of at most 2 MiB each, with no git or process call and no write, returns the advisory text when `timeout_s < 1.2 * longest`, suggested `ceil(1.5 * longest / 60) * 60`. `api.run_check` and the CLI print it before the run and put it in the JSON result as `timeout_advice`; nothing else changes.
8. **Efficiency:** add SC-6 to the scenario script (ordered procedure: cheap pins, targeted supplemental runs while code changes, one final full run each) with two labelled parts never added together: (a) synthetic stub-check scenario counts and script elapsed time, and (b) actual project figures read from the recorded results of this task and of the closed F2.5.3 task (full and targeted executions, recorded durations, elapsed verification time). The estimated saving comes only from (a) times recorded durations and is labelled an estimate; AI consumption is "not measured". The report states whether one final full run per required check is reachable and what in the actual history prevented or allowed it. Deterministic verification-strategy guidance is recorded as a future Bundle 2 recovery consideration with `decision`; no selection subsystem is built. Decision recorded with its basis: no automatic selection (every test imports the `workflow` facade, so import-based selection selects all tests; no coverage map exists).
9. **Reconciliation:** rerun the script on the final candidate and report SC-1 to SC-6 against the saved base and earlier candidate artifacts, listing the SC-5 figures that differ between the closed records and the artifact.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/infra/evalmemo.py`, `infra/gitutil.py` (no behavior change; callers only), `core/gates.py` (freshness region and the named guard functions; the approval functions are not touched), `core/scope.py`, `core/checks.py`, `core/evidence.py`, `core/rows.py`, `core/eval_context.py`, `api.py` (`_declare_scopes`, `_split_declaration`, `_shared_context`, `run_check`), `cli/commands.py` (warning and advisory printing only). Tests: `tests/test_evidence_mutations.py`, `test_scoped_freshness.py`, `test_shared_run.py`, `test_eval_context.py`, `test_evidence_counters.py`, a new `tests/test_acceptance_corrections.py`. `tools/measure_evidence_scenarios.py`. Docs: usage guide, security reference, CHANGELOG. Task records of this task only; the closed task's records are not touched.

## 5. Implementation Steps

- **S1:** F-9: `snapshot_for` in `evalmemo.py`, use it in the read-only paths, tests for repeated reads inside one evaluation, change between invocations, change during an invocation, a mutating call right after, a caller mutating the returned snapshot, and no file written (FR-1, EC-1 to EC-4, AC-1).
- **S2:** F-13: `command_digest`, bound records, `approved_declaration` with legacy handling, refusal and status wording, tests for command change and back, unrelated change, trust change, legacy record (FR-3, EC-9 to EC-12, AC-4).
- **S3:** F-10: removal path in `_split_declaration` and `_remove_scopes`, refusals, result message, tests (FR-2, EC-5 to EC-8, EC-23, AC-2, AC-3).
- **S4:** F-14: `_shared_context` latest result of any kind, supported-operations regression with a newer supplemental failure, blocked and not-applicable results during execution (FR-4, EC-13, EC-14, AC-5).
- **S5:** AC-18: named guard functions and one guard-removal test per guard, including the new guards of S1 to S4 (FR-5, EC-21, AC-6).
- **S6:** Closure discrepancy: `table_problems`, the warning, the two regressions, the engine-comparison reproduction kept as a recorded note (FR-6, EC-15, EC-16, EC-22, AC-7).
- **S7:** Timeout advisory: `timeout_advice`, printing and JSON field, tests for each branch (FR-7, EC-17 to EC-19, EC-24, AC-8).
- **S8:** SC-6 and the efficiency measurements (full, targeted, elapsed, estimated saving, AI consumption not measured) (FR-8, EC-20, AC-9).
- **S9:** Documentation and CHANGELOG; confirm the golden help and pinned signatures are byte-identical (all FR).
- **S10:** Targeted regressions for S1 to S8 (the new and touched test modules only, run as supplemental results while code changes).
- **S11:** One independent delta review of every change since abf799d (the previously unaudited fixes, the Windows timestamp correction and this task), recorded in audit.md; fix material findings before final verification.
- **S12:** Export the final corrected candidate commit as a new pinned engine and run the final lifecycle verification (recording results, stage moves, close) through it, not through the 7248519 export; the installed engine is not replaced. Final verification once on the final code: Ruff, Mypy, privacy, the full suite through that engine, the scenario script (FR-9, AC-10, AC-11); then push the branch with the closure commit and this work together, run the seven-job CI once, record verification, audit and report, close.

## 6. Important Technical Decisions

- **Removal syntax:** an empty value in the existing options instead of a new `--clear-scope` option. Reason: no help text or golden change, one parsing rule. Rejected: a new option (new surface, golden approval).
- **Binding:** the digest covers the tokenized command only, not the program path, trust record, `timeout_s`, name or `accepts_args`, so unrelated changes and machine differences never force renewal. Rejected: binding the whole check definition (renewals for unrelated edits) and binding to the trust record (couples scope to trust).
- **Legacy records:** not honored and never converted; the engine does not invent a command digest because that would fabricate an approval of the command the owner never saw. Existing declarations of this repository: none are configured (no check declares a scope today), so no renewal is needed here.
- **Memo placement:** the snapshot memo lives in the existing `evalmemo` and copies on read; no persistence, no new module.
- **Selection:** no automatic test selection; recorded basis in the spec (FR-8). A targeted result is supplemental and never satisfies a required check.
- **Timeout:** advisory only; never changes configuration; comparable history only (same command digest, full executions) and bounded to 20 files of at most 2 MiB.
- **Scope removal authorization:** removing file scope alone is conservative and needs no owner words; removing a declaration that also lists toolchain or env needs `--evidence`.
- **Engine for this lineage:** a pinned export of the candidate; the installed engine stays 1.0.4 until the owner installs a release.

## 7. Edge Cases

EC-1 to EC-4 are tests in S1. EC-5 to EC-8 and EC-23 are the refusal and result paths in S3. EC-9 to EC-12 are in S2. EC-13 and EC-14 are in S4. EC-15 and EC-16 are `table_problems` cases in S6. EC-17 to EC-19 and EC-24 are in S7. EC-20 is in S8 (a targeted pass with a stale required check). EC-21 is S5. EC-22 is the recorded reproduction in S6.

## 8. Testing Plan

AC-1: S1 tests in `tests/test_acceptance_corrections.py` and `test_eval_context.py`. AC-2 and AC-3: S3 tests. AC-4: S2 tests (command change, unrelated change, trust change, change back, legacy record). AC-5: `test_shared_run.py` through `run --also` and `run <task> <check> <targets>` only. AC-6: `test_evidence_mutations.py`, each guard removed alone. AC-7: S6 regressions plus the saved engine-comparison output. AC-8: S7 branch tests. AC-9: SC-6 output. AC-10: the final scenario run saved as `measurements/after-candidate-<hash>.json` plus reconciliation. AC-11: Ruff, Mypy, privacy, the golden and pinned-signature tests, one full suite through the engine, CI 7/7 once. During S1 to S9 only targeted test modules and the cheap pins (Ruff, Mypy, golden and signature tests) run.

## 9. Risks and Dependencies

- Shared files: `core/gates.py` and `api.py` are also edited by the Codex lane. This task touches the freshness, scope, shared-context and declaration functions and the new guard functions only, and leaves the approval functions untouched. The Codex Foundation Recovery worktree (branch `recovery/product-experience-bundle-1`, base `f98221e`, 13 uncommitted files) edits `docs/roadmap/*`, `docs/usage.md`, `tests/test_roadmap_data.py`, `tests/test_spec_rules.py` and spec-rule files. This task touches none of those except `docs/usage.md`, where it adds only a short paragraph on scope removal and the timeout advisory in a separate section; any textual conflict there is reported at integration, never resolved by expanding scope.
- Behavior risk: F-13 turns previously honored declarations into whole-repository scope until re-approved (conservative, never weaker). F-14 may exclude more participants than before (conservative).
- Timeout advisory reads other tasks' `state.json` files; an unreadable file is skipped.
- Delivery: closure commit 7248519 stays local; nothing is pushed, released, tagged or integrated, and the installed engine is not replaced, until the owner authorizes the final candidate.
- No external dependencies.

## 10. Expected Result

The five mandatory corrections are implemented with their regression and guard-removal tests, a check table out of step with recorded results is reported, a too-short timeout is flagged before the run from existing duration evidence, and a measured SC-6 shows the full-suite and targeted execution counts, elapsed time and estimated saving separately, with SC-1 to SC-5 reconciled. One independent delta review and one final verification and CI run produce the exact candidate for owner acceptance.
