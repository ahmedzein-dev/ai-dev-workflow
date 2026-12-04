# Implementation Plan: F2.3.1 — Approval Channel and Identity

> Spec: v1 · 736a62cd · 736a62cd3224c3079137f3453a689e6c015059999267d32c729debb4b5515247

## 1. Goal

Add an opt-in local interactive review at the existing spec/plan approval gates. Record the observed A1 channel and label its operator unverified.

## 2. Current Behavior

`aidw/api.py::approve` uses the existing task lock and checks stage, document readiness and plan-to-spec binding before creating a snapshot and recording evidence. Legacy approval fields and evidence are caller-supplied. `aidw/infra/text.py` currently hashes normalized UTF-8 text for cross-platform snapshot parity. Status and check output do not distinguish approval channels. F2.6.1's independently reviewed threat model documents this boundary; TD-19 remains open.

## 3. Proposed Solution

Add an opt-in interactive option to the existing approve CLI in `aidw/cli/main.py` and `aidw/cli/commands.py`; leave legacy flags and the public approval call unchanged. The existing `aidw/api.py` approval path will share a narrow eligibility/readiness check and one snapshot/state writer with an internal local-review path. A0 callers can continue to submit the existing evidence fields and cannot promote their record to A1 by adding a free-text label.

Prepare a read-only review descriptor containing task, document, gate, proposed next snapshot version, canonical full SHA-256 and previous snapshot integrity. Hash exact bytes in memory for display-to-confirmation revalidation. Show the canonical fingerprint and explain line-ending normalization; if raw and canonical checksums differ, identify both clearly. Use strict UTF-8 and a bounded standard-library diff against a valid previous snapshot. Show the full document on first approval. Show concise context first and keep all reviewed text available in the terminal using a bounded internal renderer. Refuse unsafe controls, known secret-like content, corrupted snapshots or content beyond safe review limits. Do not start an external pager or print rejected values.

Require interactive input and an explicit token containing the task, document and digest prefix for the full displayed artifact. Blank, partial, wrong, cancelled, EOF and noninteractive requests leave the gate untouched. While rendering and waiting, hold no task lock. After affirmative input, acquire the existing task lock once, verify the raw review descriptor and current artifact bytes, revalidate current gate/readiness and spec binding, then write the snapshot from the verified reviewed bytes in the existing canonical representation. If state, applicable snapshot, document or eligibility changes, refuse and ask for fresh review. Preserve existing scope around arbitrary writers outside the lock.

## 4. Affected Areas

`aidw/api.py`, approval CLI options and status/check presentation, narrow terminal-review rendering, focused synthetic tests, and minimum usage documentation.

## 5. Implementation Steps

- **S1:** Pin existing A0 outputs, snapshot validity and closure semantics. Define minimal fixed A1 channel and unverified operator metadata; map missing channels to A0 when reading (FR-1, FR-4, EC-1, EC-5).
- **S2:** Prepare and render the read-only approval context, safe diff, full fingerprint and prior integrity. Validate terminal interaction and artifact-specific confirmation without a held lock (FR-2, FR-3, FR-6, EC-2, EC-3, EC-6, EC-9).
- **S3:** Reacquire the existing lock and revalidate stage, bytes, prior snapshot, version, approved spec binding and readiness before calling the common snapshot/state writer (FR-3–5, EC-4, EC-8, EC-10).
- **S4:** Verify legacy behavior, synthetic source-authenticity limits, terminal cases, artifact races, privacy and supported platforms. Obtain independent review of channel claims and locking (FR-7, EC-7).

## 6. Important Technical Decisions

Reuse the existing approval entry point and snapshot contract. Keep A1 separate from A0 in metadata and presentation, with a fixed unverified operator label. An agent can invoke an interactive CLI. Terminal presence, Git identity, chat reference and caller-provided identity cannot independently prove a human acted. Preserve the existing record format and legacy hash algorithm. Future signed receipts and gate trust thresholds require separate work.

## 7. Edge Cases

A prior corrupt or unreadable snapshot blocks review. A non-interactive invocation cannot reuse confirmation from stdin. A different version, stage, snapshot, task or spec approval forces a fresh review. Rejected sensitive or terminal-control content is never printed. An explicit owner override uses existing documented mechanisms and skipped work remains visibly skipped.

## 8. Testing Plan

Use disposable repositories. Pin A0 records without metadata and validate compatibility without rewriting them (AC-1). Test entire first review, previous snapshot diff, both fingerprints where line endings differ, bounded rendering and cancellation paths (AC-2/3). Instrument a synthetic confirm callback to verify lock release while waiting and mutate the artifact or approval context before commit; confirm refusal without new snapshots. Test a valid A1 snapshot and spec binding through the CLI and existing API (AC-4). Simulate an agent-operated interaction and unsent-draft attribution to demonstrate the limit, and pin the unverified label (AC-5). Reuse override, preflight, TD-25 and golden regressions (AC-6). Run official unit/privacy, Ruff/Mypy and the exact Python 3.9/3.13 CI matrix, then independent audit (AC-7).

## 9. Risks and Dependencies

The F2.6.1 independent review gave GO for the threat model at `df308d5df0182f13daa481b2e26327191451b6ff`. The foundation base is `44a980f`; reconcile any later integrated gate changes at preflight. Planning evidence and exact artifact approval remain required before implementation. The user must still check genuine approval-source evidence at the existing gate. This feature leaves TD-19 open.

## 10. Expected Result

The owner can review and confirm an exact spec or plan through the local CLI, with honest channel metadata and consistent legacy behavior.
