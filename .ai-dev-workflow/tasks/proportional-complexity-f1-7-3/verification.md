# Verification: F1.7.3 — Proportional complexity review and usability register

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 237 files: no findings. | `6fb88dfdc4` | 2026-12-01T23:27:30Z | codex |
| template-compatibility | passed | Four new specs copied the prompt and passed mandatory validation. Existing spec result unchanged except template-change notice. | `6fb88dfdc4` | 2026-11-25T10:51:57Z | codex |
| unit | passed | OK | `6fb88dfdc4` | 2026-11-25T10:55:04Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

One row for every AC and EC in the approved spec and every "Done when" item, numbered DW-1, DW-2, … in
order. Status is Passed, Failed, Blocked or Not Verified. Evidence names the test, command or inspection;
for Blocked and Not Verified it says why. A check that did not run is never Passed.

| Item | Status | Evidence |
|------|--------|----------|
| AC-1 | Passed | `template-compatibility` and candidate-agent review of the four examples below. |
| AC-2 | Passed | Test-only phase review below records outcomes, effort, limitations, an essential evidence gap and open entries with follow-up. |
| AC-3 | Passed | Test-only register snapshot and simulated release hold, correction and owner acceptance below. |
| AC-4 | Passed | Candidate stayed in its isolated clone; approved F1.7.3 hashes and historical snapshots remained intact. The owner accepted the bounded valid UX-A/replacement UX-B baseline, the independent F1.7.1 audit verified its provenance, and the closed parent record is byte-preserved in `evidence/f171-baseline-final.zip` with hashes and limits in `evidence/f171-baseline-reference.md`. Pinned pre-change inputs were separate from candidate template edits. No production integration is claimed. |
| EC-1 | Passed | Routine unchanged-interaction example below. |
| EC-2 | Passed | Significant architecture example below. |
| EC-3 | Passed | Test-only review records an unavailable essential scenario and the simulated empty open-entry list after correction. |
| EC-4 | Passed | Test-only blocker disposition below exercises both permitted paths and preserves mandatory guarantees. |
| EC-5 | Passed | Candidate work stayed isolated while the baseline was pending. The owner-accepted valid baseline was later independently verified and preserved; DEP-3's data requirement is now Verified with a durable evidence reference. A separate integration/rollout authorization hold remains. |
| DW-1 | Passed | Candidate-agent review of all three assessment depths, including two significant-change examples. |
| DW-2 | Passed | Candidate-agent review of the test-only phase review and register snapshot. Actual phase review remains scheduled. |
| DW-3 | Passed | Approved F1.7.3 hashes match; candidate source remained isolated and the F1.7.1 parent records, approvals and bounded baseline archive are preserved. Independent parent audit and owner acceptance are cited in `evidence/f171-baseline-reference.md`; separate production integration still requires authorization. |
| DW-4 | Passed | The isolated candidate's configured `unit` check passed 243/243 at source fingerprint `6fb88dfdc4`. Latest official `privacy` scanned 237 files, including the baseline reference, archive and integration rehearsal note, with zero findings at the same fingerprint. The archive's 30 source files were separately scanned before packaging and byte-compared after packaging; the scanner does not inspect ZIP internals as text. Earlier failed attempts remain in check history. |

## Behavioral checks

The `template-compatibility` check used installed v1.0.1 in disposable repositories inside this clone.
Task creation copied the updated template and recorded its hash in all four cases. Normal spec
validation reported zero mandatory violations for the completed routine, small, significant
interaction and significant architecture examples. The routine case used one unchanged-interaction
statement. The small case justified a reset action against manual edits. The significant interaction
case considered preview defaults, batch review and single-record alternatives. The architecture case
stated unchanged interaction and considered the trade-off between shared validation and local
availability. These are candidate-agent assessments of the examples.

The copied approved task's spec-check result was identical using the original and updated templates,
apart from the expected template-change notice. The template differs from the starting version
by the prose insertion alone.

### Test-only phase-review example

All scenarios, measurements, identifiers and decisions below are synthetic. This exercise models a
release review where UX-A and UX-B are applicable after their scheduled evaluations in Product
Experience §7. UX-E is unavailable before its scheduled first run in Phase 14 and is outside the
simulated gate's scope.

| Scenario | Applicability and outcome quality | User effort | Evidence and limitations |
|----------|-----------------------------------|-------------|--------------------------|
| UX-A | Applicable. The current and comparison runs both passed their simulated required checks. | Four user replies, including two repeated confirmations, versus two in the comparison run. | Illustrative simulated counts for `fixture-A-current` and `fixture-A-reference`; these are not observed UX-A results. The example applies the same task and reply-count method to both. One task cannot support a broader inference. These references are illustrative identifiers for this table. |
| UX-B | Applicable. Outcome unavailable. | Unavailable. | The simulated task transcript and check results are missing. Essential evidence is blocked, so this scenario has no result and the phase decision awaits evidence. |

Open entries in this snapshot include UXR-TEST-1. The phase reviewer follows up on both its correction
and the missing UX-B evidence before presenting the simulated phase decision to the product owner.

| ID | Problem | Evidence | Severity | Status | Follow-up |
|----|---------|----------|----------|--------|-----------|
| UXR-TEST-1 | Repeated confirmations interrupt routine fixes. | Illustrative simulated UX-A comparison above; not real baseline evidence. | Blocker | Open | Feature owner removes repeated confirmations and the phase reviewer reruns UX-A. |

In this exercise, routine fixes take more user effort without improving the checked outcome.
Repeated prompts risk delaying time-sensitive fixes and conditioning users to confirm prompts
without reading them. The simulated release stays held while the blocker is open.

- **Simulated correction.** The feature owner removes the redundant prompts. The phase reviewer
  confirms the correction by rerunning UX-A, closes UXR-TEST-1 and records that the example has no
  open usability entries. The essential UX-B evidence is still outstanding.
- **Simulated owner acceptance.** If the product owner explicitly accepts the open blocker for a
  time-sensitive release, the decision records the urgent fix as the rationale, confirmation
  fatigue and delay as the risks, and an assigned correction and rerun before the next release as
  the follow-up. Acceptance addresses the usability hold only. Mandatory security, approvals and
  verification still apply, and the essential UX-B gap remains open.

## Limitations

The candidate workspace and Git root resolve to the isolated `pilot-f173` clone. The approved task
records assign the pinned inputs to the independent F1.7.1 baseline owner. The owner-accepted,
independently verified valid UX-A and replacement UX-B baseline is now preserved in a byte-verified
parent record archive under this task's `evidence/` directory. The original unauthorized UX-B run
is documented separately and excluded. DEP-3's data requirement is Verified; this does not authorize
production integration or rollout. Actual phase reviews and product-owner decisions belong to their
scheduled gates. Fixture-composition, runtime, interaction-capture and shared-host read-isolation
limits are retained in the reference record.

The stable engine excludes the workflow directory from scope attribution and source fingerprints.
Git diff and the template compatibility check provide separate evidence for the prospective
template change. The checked template has SHA-256
`fb24138f2a8cbe58b98c185ce4c30d9f227a6d6c4668ee7bc66b83fc0ac5c4b3`.
The independent audit was GO for the isolated candidate at its recorded fingerprint. An integrated
source diff and evidence audit remains required before any production integration or release claim.
An isolated rehearsal from the current development commit applied only the two candidate edits,
matched the candidate's full source fingerprint, and passed 243/243 local unit tests, Ruff, Mypy,
privacy and diff checks; see `evidence/integration-rehearsal.md`. It has no GitHub CI run or
independent audit of the integration mechanics, and is not a production merge.

An earlier privacy scan found five home-directory paths in two historical `command` fields for
`template-compatibility` checks in this task's `state.json`. The installed v1.0.1 engine offers no
supported record-redaction command. A private, permission-restricted backup of the exact original
state was kept outside the publishable task records. Only those two `command` fields were sanitized:
each of the five machine-specific path arguments is now marked `<REDACTED_LOCAL_PATH>`. These
sanitized strings are **not** the original executed commands. A parsed-record comparison confirmed
that approval evidence, check results, timestamps, fingerprints, task history and all other fields
were unchanged. The earlier failed privacy checks remain in the history; the subsequent official
privacy run passed with no findings, and record consistency passed with the expected warning that
the prospective template changed after this task was created.

An initial unit run used the operating system's default temporary directory. A later in-clone run
exposed test fixture interference from the parent Git repository and active task; its failures are
retained in the check history. The final unit run passed all 243 tests with scratch files inside the
candidate clone. A Git discovery ceiling and a temporary official workflow pause isolated the
fixtures; the task returned to active TESTING immediately after the run. No test was weakened or
removed.

## Dogfooding observations for later review

- A legitimate prospective template update causes the official consistency check to warn that the
  current template differs from the one recorded at task creation. The approval snapshots remain
  valid; the wording may need clearer distinction between expected template evolution and drift.
- Command-evidence privacy redaction required a **direct, narrowly scoped edit of this task's
  `state.json`**, because the installed v1.0.1 engine has no supported sanitization command. It
  replaced five machine-specific path arguments in two historical `command` fields with an explicit
  redaction marker; it did not rewrite the executed commands in reality or alter their outcomes.
  The original is retained only in a private mode-0600 backup under the ignored `build/` directory.
  `git check-ignore` confirms the backup is excluded from Git, and it is excluded from shared task
  artifacts. The independent reviewer compared the original and sanitized parsed records.
- The first in-clone test rerun encountered temporary-fixture discovery of the parent Git repository
  and active task. The failed attempts remain in check history; bounded Git discovery and an
  official temporary pause allowed the unmodified full suite to pass. This is evidence about test
  isolation and workflow effort, not a reason to weaken tests or change the current feature.

Assess whether these observations warrant entries or follow-up through the existing project
usability-register and technical-debt procedures. No engine change, second register, roadmap edit
or new implementation task is included in this candidate.

## Isolated candidate CI

Commit `bff6d41d304649d3ec249925570b2edfe1de883d` passed [all seven GitHub CI jobs](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/46925983401), covering Ubuntu, macOS and Windows with Python 3.9 and 3.13, plus Ruff and Mypy. This run applies to the isolated source commit. Combined source verification and integration authorization are tracked separately.

## Combined source and integration

Exact combined commit `5b32250f1174d801582d06b5e067ab6b4d365286` passed [CI 7/7](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47065472855) and independent scoped review. Fast-forward integration was verified on the foundation branch. The individual workflow check rows above remain evidence of their isolated source fingerprints.
