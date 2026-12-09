# Implementation Plan: Bundle 2 P-B: decision records and approvals: F5.1.1, F5.1.2, F5.2.1, F5.2.2, F5.2.3, F5.5.2

> Spec: v1 · 340c0ac2
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Implement spec FR-1 to FR-11: typed, revision-guarded ADR records with a fixed lifecycle, alternatives, criteria, typed claims, sourced numbers, classification, a delegation policy and recorded conflicts; an eligibility check that every `decision:` approval passes before review and again under the publication lock; a one-screen decision presentation; and a receipt-derived approval counter. Owner decisions OD-1 to OD-5 are applied as approved (strict eligibility, Markdown policy under the baseline scope, read-only receipt counter, trimmed case-insensitive `must`, one task).

## 2. Current Behavior

- `skills/ai-dev-workflow/scripts/aidw/records/engineering.py`: ADR requires only `title`, `problem` and `slug`; `validate(writing=True)` accepts ADR, CMP and DGM status only in `None`, draft, proposed or as-is, so `approved` is refused but so are the other lifecycle statuses.
- `skills/ai-dev-workflow/scripts/aidw/store/engineering.py`: `create` sets ADR status draft; each ADR has its own file `decisions/ADR-nnnn-<slug>.md`, so the file revision is the ADR revision; `update` is guarded by that revision; `_view` labels every ADR `approval: unverified`.
- `skills/ai-dev-workflow/scripts/aidw/core/generic_approvals.py`: `_target` accepts any canonical ADR as `decision:`; `prepare` and `_confirm` (under `store._locked()`) snapshot members and compare bytes, but nothing about the ADR content is checked, so a minimal draft ADR is approvable; `status` derives current or stale coverage per scope; receipts live in `.ai-dev-workflow/engineering/approval-receipts/<sha256(scope)>.json` with a 32-version history.
- `skills/ai-dev-workflow/scripts/aidw/cli/generic_approvals.py`: `review` prints JSON (`scope`, `members`, `manifest_sha256`, `confirmation`); `approve --interactive` prints `Review.render()` and asks for the fingerprint.
- `skills/ai-dev-workflow/scripts/aidw/core/requirements.py` and `skills/ai-dev-workflow/scripts/aidw/cli/requirements.py`: the typed-edit pattern (FIELDS, REQUIRED, `view`, `write` with record ID and expected revision); REQ `priority` is free text.
- `skills/ai-dev-workflow/scripts/aidw/api.py` `decision()`: free-text task decisions stored in each task's `state.json` `decisions` list, read through `skills/ai-dev-workflow/scripts/aidw/store/state.py` (`list_tasks`, `load_state`).
- `tests/test_generic_approvals.py` creates minimal ADRs (`slug`, `title`, `problem`, status draft) and approves them; `tests/test_engineering_store.py` asserts that writing `approved` is refused; `tests/test_package.py` enforces import layers and no cycles; `tests/golden/workflow-help.txt` pins the CLI help.

## 3. Proposed Solution

One new core module and one new CLI module following the requirements and questions pattern, one eligibility call in the approvals code, and one widened writing rule.

- **`core/decisions.py`** (new, layer core, imports `records`, `store` and `infra` only, never `core/generic_approvals.py`): the ADR field schema (`FIELDS`, `ENGINE_FIELDS`, `REQUIRED_FOR_APPROVAL`), `validate_changes`, `view(record, receipts)` that derives the displayed status, `write` (create or revision-guarded edit, like `core/requirements.write`), `set_status` (transition table), `classify`, `delegate`, `eligibility(store, ids)` returning per-member problem lists, `require_eligible(store, ids)` raising one aggregated `WorkflowError`, `present(...)` returning the summary text, `interactions(receipts)` and `legacy_entries(repo)`. Receipt data is passed in as plain dictionaries produced by the existing `generic_approvals.status(..., history=True)`, so the module has no dependency on the approvals module.
- **`cli/decisions.py`** (new, follows `cli/questions.py` and `cli/requirements.py`): `decisions create|edit|status|classify|delegate|list|show|present|interactions|policy init`. Structured fields are supplied as a JSON object file (`--file PATH`, `-` for stdin) and simple text fields as flags. The CLI enumerates receipt files, calls the existing `approvals.status(repo, scope, history=True)` for each scope read from the file, and hands the results to the core functions; it also reads the delegation-policy receipt status for `delegate`.
- **Eligibility hook** in `core/generic_approvals.py`: `prepare` calls `decisions.require_eligible` for the `decision:` members after `_members`, and `_confirm` calls it again inside `store._locked()` after `_snapshots`; `status`, receipt schema, channels, history bound and non-decision scopes stay unchanged.
- **Presentation** in `cli/generic_approvals.py`: for scopes with `decision:` members, `review` JSON gains a `presentation` text field and `approve --interactive` prints the summary before the unchanged `Review.render()` output.
- **Writing rule** in `records/engineering.py`: ADR writable statuses become draft, proposed, under-discussion, rejected, deferred, superseded and needs-re-evaluation (plus legacy `None`); CMP and DGM keep their current list; `approved` stays refused for all.

Each structure follows an existing one: typed edits follow `core/requirements.py`, the CLI follows `cli/questions.py`, the hook reuses the existing lock and refusal style of `_confirm`, and the summary follows the line-bounded rendering of `core/approval_review.py`.

## 4. Affected Areas

- New: `skills/ai-dev-workflow/scripts/aidw/core/decisions.py`, `skills/ai-dev-workflow/scripts/aidw/cli/decisions.py`, `skills/ai-dev-workflow/assets/templates/delegation-policy.md` (read through the existing `record_template` in `skills/ai-dev-workflow/scripts/aidw/store/config.py`, so it ships inside the skill folder like the existing record templates; S12 confirms it with the install and package tests), `docs/decisions.md`, `tests/test_decisions.py`, `tests/test_decision_approvals.py`.
- Changed: `skills/ai-dev-workflow/scripts/aidw/records/engineering.py` (ADR writing statuses), `skills/ai-dev-workflow/scripts/aidw/core/generic_approvals.py` (two eligibility calls), `skills/ai-dev-workflow/scripts/aidw/cli/generic_approvals.py` (presentation field and interactive summary), `skills/ai-dev-workflow/scripts/aidw/cli/main.py` (register `decisions`).
- Tests changed: `tests/test_generic_approvals.py` (eligible ADR fixtures), `tests/test_engineering_store.py` (status rule), `tests/golden/workflow-help.txt`; `tests/golden/workflow-public-names.txt` and `tests/golden/workflow-public-signatures.txt` only if `workflow.py` re-exports change (not planned).
- Docs: `docs/engineering-records.md`, `docs/usage.md` (command list), `skills/ai-dev-workflow/references/planning-and-implementation.md` and `skills/ai-dev-workflow/references/specification.md` (decision guidance owed by F5.5.1), `CHANGELOG.md` (Unreleased).
- Not touched: receipt files and schema, `core/approval_review.py` hashing, gate table and stages, `api.decision` and its state entries, the store contract outside the writing rule, roadmap files, historical task records, the installed engine, FlutterOps.

## 5. Implementation Steps

- **S1:** Widen the ADR writing rule in `records/engineering.py` to the seven non-approved statuses, CMP and DGM unchanged, `approved` still refused (FR-2); tests in `tests/test_engineering_store.py` for each ADR status, `approved` refused, `under-discussion` refused for CMP.
- **S2:** `core/decisions.py` schema and typed writes: `FIELDS` (FR-1 list), engine-managed fields (`status_reason`, `status_evidence`, `superseded_by`, `listed_at_gate`, conflict `recorded_revision`) that create and edit refuse, entry validation for `alternatives` (two or more with `name`, `advantages`, `disadvantages`, `cost`, `complexity`, `risk`, or `only_one_reason`), `criteria` (weight only with `weight_approval`), `claims` (five types, source for fact, estimate, assumption), `numbers` (`value`, `unit`, `source`, `assumptions`), `requirements` refs that must exist as REQ, CON or ASM and become the record `refs`; empty text and unknown fields refused; `view` marks missing fields unresolved and unknown stored fields flagged; create starts draft through `EngineeringStore.create`, edit uses `update` with the expected revision (FR-1, FR-3, FR-4; EC-1, EC-11, EC-13, EC-14; AC-1); tests in `tests/test_decisions.py`.
- **S3:** Lifecycle `set_status` with the FR-2 transition table, required `--evidence` and reason for rejected and deferred, reason for needs-re-evaluation, existing `--superseded-by` ADR for superseded, rejected terminal, `approved` never accepted; `view` derives "approved" only when the latest receipt version of some scope lists the ADR with its current revision, and "changed since approval" when a receipt lists it with another revision (FR-2; EC-3; AC-2); tests for every permitted and forbidden transition and for the derived display.
- **S4:** Classification and conflicts: `classify` with `class_reason` naming a D-023 test or why none applies, refusing `delegated` when a consequential test is named; conflicts append-only, `recorded_revision` set by the engine from the REQ's current revision, a missing REQ refused on add, resolution `requirement-changed` only when the REQ revision differs, `decision-changed` with the owner's words in `resolution`, resolved entries cannot reopen or be removed; `is_must` = trimmed, case-insensitive `must` (FR-5, FR-8; EC-5, EC-6, EC-7; AC-4 unit part); tests per case including `Must`, ` must `, `should`, empty and absent.
- **S5:** `eligibility` and `require_eligible` in `core/decisions.py`: consequential, status proposed, FR-3 required text present, FR-4 claims and numbers valid, no unapproved weight, no open conflict with a must REQ, no conflict with a missing or unreadable REQ; problems are field and reference names only, never values (FR-7, FR-8; EC-2, EC-5, EC-6); pure tests over store fixtures.
- **S6:** Hook the check into `core/generic_approvals.py` `prepare` (before snapshots) and `_confirm` (inside the lock, after `_snapshots`), one aggregated refusal naming each member, nothing published; confirm `store.read` inside the lock does not re-acquire it; update `tests/test_generic_approvals.py` with an `eligible_adr()` fixture helper so the existing assertions run unchanged in meaning, and add tests for mixed sets, a member turned ineligible between review and confirm, 17 members and full history (FR-7; EC-2, EC-4, EC-12; AC-3, AC-4) in `tests/test_decision_approvals.py`.
- **S7:** Delegation policy: `policy init` writes `.ai-dev-workflow/engineering/delegation-policy.md` from the D-023 template and refuses to overwrite; `delegate` records class delegated only when `status single:baseline:.ai-dev-workflow/engineering/delegation-policy.md` is current, reporting missing, unapproved or stale otherwise; `listed_at_gate` stays empty until `decisions present` lists the ADR, which then records the scope and time through a revision-guarded update; the owner veto is `status rejected --evidence`; delegated ADRs are refused as members by S5 (FR-6; EC-8; AC-5); tests for all three refusals, one listing, and set refusal.
- **S8:** Presentation and counter: `present` renders per decision recommendation, why, risks and limits (disadvantages, open unknown, estimate and assumption claims, open non-must conflicts, the advisory "consider a spike or proof of concept" for estimates or unknowns the recommendation depends on), what approving means, and what happens next, then delegated decisions awaiting veto; hard limit of 40 lines of 100 characters with an "n more, use --details" line; `interactions` counts confirmed receipt versions and covered ADRs per scope and in total, labelled "measured from receipts", reviews and turns "unavailable", stale receipts counted and labelled not current, unreadable receipts "unavailable", no comparison with F1.7.1 (FR-4 advice, FR-9, FR-10; EC-9, EC-10; AC-6, AC-7); tests for long text, 20 alternatives, three decisions, empty and stale receipts.
- **S9:** `cli/decisions.py` and registration in `cli/main.py`: all actions, `--file` JSON input, `show --details`, `list` with legacy task decisions from `state.json` shown as "recorded (delegated), legacy format", read-only; `engineering-approvals review` JSON gains `presentation` for decision scopes and the interactive path prints it before the unchanged snapshots, fingerprint and unverified-operator notice; regenerate `tests/golden/workflow-help.txt` (FR-1 to FR-10 CLI surface, FR-5 legacy listing, FR-9; AC-6); CLI tests through the engine entry point.
- **S10:** Scenario fixtures in `tests/test_decision_approvals.py`: Scenario-B style (three related eligible ADRs approved by one `set:` message, each with its own revision and SHA-256, all current, one edited afterward shows changed since approval and the set is stale) and Scenario-H style (open must conflict refuses the set, resolution by changed REQ revision and by owner-worded decision change each make it approvable) (AC-3, AC-4, AC-8).
- **S11:** Documentation: `docs/decisions.md` (ADR guide, lifecycle, claim types, delegation policy, conflict rule, approval flow, limits including no automatic conflict detection and no tamper detection of event history), `docs/engineering-records.md`, `docs/usage.md`, the decision guidance in `skills/ai-dev-workflow/references/planning-and-implementation.md` and `skills/ai-dev-workflow/references/specification.md` (challenge, expose risks, offer alternatives), and `CHANGELOG.md` Unreleased including the F2.7.2 behaviour change for `decision:` targets (FR-11).
- **S12:** Local verification and review: full unit suite, goldens, `tests/test_package.py` layers, ruff, mypy, `tools/prepublish_check.py`, `tools/check_version_consistency.py`, the engine's configured `unit` and `privacy` checks; a separate-context reviewer audits eligibility, the hook placement, conflict resolution and presentation bounds; Critical and Important findings are fixed and rechecked before TESTING (Done-when items).

## 6. Important Technical Decisions

- Eligibility runs in `prepare` and inside the `_confirm` lock, not in `status`: review refuses before the owner is asked, the lock closes the review-to-confirm window (EC-4), and `status` keeps reporting old receipts for legacy ADRs as the spec's impact notes require. Rejected: a check only in the CLI, which the API path would bypass.
- `core/decisions.py` never imports `core/generic_approvals.py`; the CLI passes receipt data in. This keeps the layer test acyclic now that the approvals module imports decisions.
- Derived "approved" is per ADR: the ADR's current revision equals the revision recorded for it in the latest receipt version of a scope. This gives AC-3 exactly: an edited member shows "changed since approval" while unchanged members still match their own receipt entry, and the scope status (unchanged code) reports the set stale.
- Receipt enumeration lives in `cli/decisions.py` and goes through the existing `status` function per scope, so no new receipt reader or schema code is added to the approvals module.
- Structured fields enter as a JSON object file; per-entry flags for nested lists would be long and error-prone. Rejected: free Markdown parsing.
- Conflicts are append-only with engine-set `recorded_revision`; the client cannot forge the revision that a requirement-changed resolution is compared with.
- `listed_at_gate` is written only by `decisions present`; `engineering-approvals review` stays read-only and shows the same delegated list without recording it.
- Size estimate about 520 lines in `core/decisions.py`, 170 in `cli/decisions.py`, 25 in the approvals modules and 700 in tests, within the spec's single-task bound, so the OD-5 fallback split is not used.

**Consequential decisions:** The plan's consequential choices are the eligibility hook placement in `prepare` and under the `_confirm` lock, the per-ADR revision rule for the derived approved display, and making `decisions present` the only writer of `listed_at_gate`; each follows an owner-approved spec rule (FR-7, FR-2, FR-6, OD-1) and is covered by a named test, and plan approval records the owner's acceptance of them.

**Diagrams:** Applicable — the ADR lifecycle is a state machine, shown below as the transition table that S3 implements and tests.

```text
draft -> proposed | under-discussion | rejected | deferred
proposed <-> under-discussion ; proposed | under-discussion -> rejected | deferred
deferred -> proposed ; needs-re-evaluation -> proposed ; rejected: terminal
any non-draft (not rejected) -> needs-re-evaluation | superseded (explicit command)
approved: derived from a current receipt, never stored
```

## 7. Edge Cases

- EC-1: edits pass the expected revision to `EngineeringStore.update`; a stale revision is refused with the existing reload message (S2).
- EC-2 and EC-4: one aggregated refusal at review and under the confirm lock; any problem stops publication of the whole scope (S5, S6).
- EC-3: derived display only; the stored status and receipt history are untouched (S3).
- EC-5, EC-6, EC-7: missing REQ blocks and cannot be resolved; priority compared trimmed and case-insensitively; requirement-changed refused while the revision is unchanged (S4, S5).
- EC-8: `delegate` checks the baseline receipt status and refuses missing, draft, stale or unavailable (S7).
- EC-9: line and width bounds enforced by the renderer with an explicit overflow line (S8).
- EC-10, EC-11: zero counts and "unavailable" labels; legacy ADRs show unresolved fields; unknown fields refused on write, flagged on read (S2, S8).
- EC-12: the existing 16-member and history-full refusals are kept and tested with eligible members (S6).
- EC-13, EC-14: entry validation and the existing secret check refuse before any write (S2).
- Technical failures: an unreadable ADR or REQ during eligibility is a problem, not a pass; an unreadable receipt file is "unavailable" in list and interactions; an interrupted present write leaves the ADR at its prior revision and the next present lists it again.

## 8. Testing Plan

New tests live in `tests/test_decisions.py` (records, lifecycle, classification, conflicts, eligibility, presentation, counter, CLI) and `tests/test_decision_approvals.py` (hook, refusals, Scenario-B and Scenario-H fixtures); existing tests are updated in `tests/test_generic_approvals.py`, `tests/test_engineering_store.py` and the help golden.

| Item | Proven by | Step |
|---|---|---|
| AC-1 | create with alternatives, sourced claims, approved weight; refusals for weight without approval, unsourced number, unknown field | S2 |
| AC-2 | every permitted and forbidden transition, `approved` refused, rejected terminal, superseding without successor refused | S1, S3 |
| AC-3 | Scenario-B fixture: one receipt, per-member revision and SHA-256, all current, one edit shows changed since approval, set stale | S3, S6, S10 |
| AC-4 | incomplete, draft, delegated and must-conflict members refuse the whole scope with no receipt; both resolutions make it approvable | S4, S5, S6, S10 |
| AC-5 | missing, unapproved and stale policy refused; current policy records, listed once, refused as set member | S7 |
| AC-6 | five parts per decision, 40 lines of 100 characters, delegated list, `--details`, interactive review keeps snapshots and notice, JSON keeps existing keys | S8, S9 |
| AC-7 | per-scope and total counts measured from receipts, unavailable labels, no comparison text | S8 |
| AC-8 | full suite with updated fixtures, goldens, package layers, Scenario-B and Scenario-H | S6, S10, S12 |
| EC-1 to EC-14 | the tests named in section 7 for each EC | S2 to S8 |
| DW-1 to DW-4 | matrix complete; EC tests; suite, privacy check and independent review; docs, golden help, changelog and OD record | S11, S12 |

**Validation strategy:** Each FR has unit tests written in the step that implements it; the approval guarantees are proven end to end through the public `prepare`, `confirm` and `status` functions and the CLI, including a forced change between review and confirm; the unchanged F2.7.2 assertions with eligible fixtures prove no regression of receipt semantics; the help golden and layer test prove the CLI and import boundaries; a separate-context review checks the security-relevant paths before TESTING. Platform proof beyond the local host uses the existing CI workflow only with the owner's separate push authorization.

## 9. Risks and Dependencies

- Existing F2.7.2 tests use minimal draft ADRs and will fail once eligibility is enforced; S6 replaces them with an eligible-ADR helper and keeps each assertion's meaning; the behaviour change is recorded in the changelog (OD-1).
- Projects with ADRs approved before this change keep their receipts and status display but cannot re-approve them until complete; stated in the changelog and `docs/decisions.md`.
- Lock re-entry: eligibility reads ADR and REQ records inside `_confirm`'s lock; `list_records` takes no lock today, and S6 adds a test that would deadlock or fail if that changed.
- Shared files with P-A (`core/generic_approvals.py`, `docs/engineering-records.md`, `tests/golden/workflow-help.txt`, `CHANGELOG.md`): this task owns the approvals hook; conflicts are resolved at merge by rebasing, with P-A merged first if it lands earlier.
- Dependencies: F2.7.1, F2.7.2 and F4.3.1 are done; D-022 and D-023 are accepted; cross-platform CI needs the owner's push authorization; no external package is needed.

**Design analysis:** The design adds one leaf module for decision rules and one CLI module, and touches the approval path at exactly two call sites that already own snapshot comparison and locking, so the approval guarantee is extended without a second approval mechanism. Approval state is derived from receipts rather than stored, which removes any write path for `approved`. The module boundary (core decisions without approvals import, CLI composing both) keeps the layer graph acyclic and lets the API path inherit the same refusals.

**Capacity analysis:** Applicable and bounded — eligibility reads at most 16 ADRs plus the REQ records their conflicts name; the receipt scan in `list` and `interactions` reads each scope file once, each bounded by the existing 32-version and 1.8 MB limits; presentation output is capped at 40 lines; ADR listing is linear in the number of ADR files, the same as `requirements list` today.

**Failure analysis:** Every failure direction is closed: an unreadable ADR, REQ or receipt yields a refusal or "unavailable", never an approval or an approved display; a change between review and confirm is caught under the lock by both byte comparison and the repeated eligibility check; a partial `present` write is revision-guarded and repeatable; a policy edited after approval makes `delegate` refuse because the baseline receipt is stale. The residual risk is a conflict the agent did not record, which the spec places outside engine detection and the documentation states.

**Security review:** No new trust input is accepted: approved cannot be written, weights and owner-veto and owner-resolution text require owner words, `recorded_revision` cannot be supplied by a client, and every field passes the existing secret check before any write. Refusal messages name members, fields and reference IDs only, never field values. Receipts, channels, the unverified-operator notice and the A1 terminal requirement are unchanged, and the interactive review still shows the full hashed snapshots after the summary so the summary cannot hide content from the approver.

## 10. Expected Result

A developer records structured ADRs through `decisions`, moves them through the lifecycle, classifies them, records conflicts and delegated decisions under an approved policy, and approves one or several consequential ADRs with one hash-bound message; any incomplete, non-proposed, delegated or must-conflicted member refuses the whole scope at review and at confirm; the review opens with a one-screen summary followed by the unchanged snapshots; `decisions list` shows approved only for ADRs whose current bytes a receipt covers; `decisions interactions` reports receipt-measured counts; all existing tests pass with eligible ADR fixtures.
