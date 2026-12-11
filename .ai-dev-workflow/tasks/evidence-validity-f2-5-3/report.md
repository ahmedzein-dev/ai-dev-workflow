# Final Report: Evidence validity: F2.5.3

## 1. Overall Status

**Status:** Completed with Limitations

All 20 acceptance criteria, 42 edge cases and 5 Done-when items are Passed. The status is not plain Completed because the independent review covered the diff up to commit abf799d and not the later fixes, four Minor review findings are deferred, and no AI-usage saving is claimed or measured (see sections 5, 6 and 8). Nothing is merged, tagged, released or installed.

## 2. What Was Implemented

- **Contexts that say what changed:** an evidence context carries `binding`, `definitions` and `code` components; refusals name each differing component, the changed-file count and up to 20 paths, what remains valid and the exact next step. A context recorded by an older engine is accepted exactly as before when its combined digest is equal.
- **Rows stay in place:** acceptance rows are classified check-backed, judgment-based or mixed from their evidence cells. A code-only change at TESTING re-entry keeps the matrix: check-backed rows stay, Passed judgment-based and mixed rows become Not Verified with a marker, and the move to AUDIT needs only the agent-written `confirmed-at:<10 hex>` token (no stage cycle). Approval or definition changes reset as before. The engine never writes Passed.
- **Scoped freshness:** `init --update --depends-on/--toolchain/--env --evidence` records an owner-approved scope for a required command check (an A0 attestation, not proof). Privacy, security, secret and scan checks need exactly `**`. A new freshness state `not-established` covers unavailable inputs. Audit and report currency always use the whole-repository fingerprint.
- **Shared runs:** `run <task> <check> --also <tasks>` executes once and records one engine-produced entry per explicitly named, validated task, under per-task locks and two 30 second deadlines. Per the owner amendment, a paused task may receive the entry without being resumed (its stage, status and the ACTIVE pointer never change); a closed task, a task marked active that the ACTIVE pointer does not identify, and a check with a parser are excluded.
- **Counters, carry-over, delta review, evaluation context:** five separately labelled values in `status`; completed-step marks carry over an amendment only with an identical plan hash, the same `evidence_semantics` and a verified checkpoint; delta reviews are verified against the task's audit history; read-only commands and hooks evaluate once per invocation through an in-process memo.
- **Also:** the environment observation rejects metadata nested deeper than 16 levels (F2.5.1 audit F-12); documentation (usage, security, configuration), CHANGELOG, golden help (approved by the owner) and the measurement script `tools/measure_evidence_scenarios.py`.

## 3. Specification Compliance

All AC-1 to AC-20, EC-1 to EC-42 and DW-1 to DW-5 are Passed in verification.md. The owner amendment of FR-12, FR-13, AC-11 and EC-10 is recorded as a task decision and supersedes the approved spec text on paused tasks only. Three rows (AC-20, DW-4, DW-5) rest on records, the owner's chat approval and CI, not on a `check:` reference, so the engine did not validate their evidence. Deviations from existing tests and settings are D-1 to D-5 in verification.md (including a raised unit-check timeout from 900 to 1800 seconds).

## 4. Testing Results

- Unit check (engine run): 972 tests, 10 skipped, passed in 987 s; privacy: 796 files, no findings. Ruff and Mypy pass at the pinned versions. CI run 48667770233 on 4ccc446: 7 of 7 jobs (lint, Ubuntu, macOS and Windows on Python 3.9 and 3.13); the macOS 3.13 job was rerun once because no runner was acquired.
- **Measured, before (base f98221e) and after (candidate), same machine, Python 3.13.2:** unit executions in the replayed incident 4 and 3; stage cycles 0 and a first refusal naming the exact token; shared run one execution for three tasks; 64-ADR warm medians `approval_status` 2.087 s to 0.105 s (4 set scopes) and 4.678 s to 0.144 s (64 single scopes), `status` 4.208 s to 0.128 s and 9.395 s to 0.175 s. The 1 s objective is met.
- **Estimated, not measured:** the 731.3 s projected unit-check time used to turn avoided executions into avoided seconds. No AI usage saving is claimed.
- The first CI run found a real defect on Windows Python 3.13 that unit tests on macOS had not shown: a step mark and its checkpoint read the clock separately, so carry-over could fail across a second boundary. It is fixed and pinned by a test that fails without the fix.

## 5. Code Audit

One independent read-only review (a subagent) of the complete diff at abf799d found no Critical issues and five Important ones (F-1 to F-5); all are fixed. Nine Minor findings: F-6, F-7, F-8, F-11 and F-12 fixed; F-9 (file snapshot not memoized), F-10 (a toolchain or env declaration cannot be removed through the CLI), F-13 (declaration approval not bound to the command) and F-14 (supplemental failures during a shared run) are Deferred. The fixes were verified by paired tests, the full suite and CI, not by a second review.

## 6. Edge Cases and Regression Risks

- A declaration is an A0 attestation: a process running as the same account can edit both the declaration and its record (D-048 is outside this task).
- Behavior changes with nothing declared are additive output (run note, evidence measurement lines, `status --json` keys) and the code-only TESTING re-entry that no longer resets the matrix; older state stays valid.
- The reconfirmation token is the agent's attestation bound to the whole-repository fingerprint; it never marks a row Passed or replaces a check or review.
- The unit check now needs about 16 minutes; its configured timeout was raised to 1800 seconds.

## 7. Pending Dependencies

None for this task. Integration into the main line, a release, a tag and any installed-engine replacement are not done and need the owner.

## 8. Next Actions

- Owner decision on integrating `phase-2/f2-5-3-evidence-validity` (pushed for CI only; nothing merged).
- Optional follow-ups under later tasks: memoize the file snapshot (F-9), allow removing a toolchain or env declaration through the CLI (F-10), bind the declaration approval to the command (F-13), detect supplemental failures during a shared run (F-14).
