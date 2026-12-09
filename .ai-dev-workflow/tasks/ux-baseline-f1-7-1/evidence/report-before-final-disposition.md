# F1.7.1 — Baseline evidence report for owner review

**Status:** Active at AUDIT; all six implementation steps and required TESTING checks are complete. Independent parent audit is GO for bounded baseline evidence and owner review, NO-GO for formal closure or F1.7.3 integration. This is a review draft, not task closure or integration permission. The installed engine's highest currently allowed outcome is `Partially Completed` because F-1 is owner-Accepted and F-4 remains Critical/Open. A transition to FINAL_REPORT was refused while F-4 is Open.

## Runs and authorization

UX-A is the valid completed small-fix run; its endpoint, measurements and genuine approvals remain unchanged. The original UX-B passed 13/13 tests, but implementation followed a recorded plan approval sourced from an **unsent owner draft**. It is preserved as a workflow violation, not a qualifying run. Its test and code-audit results remain historical technical observations. See `evidence/ux-b-approval-integrity.md` and F-4 in `audit.md`.

Following owner approval of revised parent plan SHA-256 `cd06f4bbeb356bd70cda1bcc4fe27d037ac7ff23e22faa6238a7cf5439ae517b`, a separate 28-file UX-B replacement was seeded from development source `060b54b6769509350a801bd9aa8434362b600c00`. It excluded unintended machine-specific bytecode in the original 29-file seeds. The installed manager and fixture skill copies match official v1.0.1 commit `6a7cba0da146421e51988edf386fbfb3adda5f20`. Configuration, template and rules pins are in `evidence/ux-b-replacement-seed-manifest.json`. These are controlled Python fixtures, not the full 225-file source tree or a mobile app.

The replacement specification received an actual owner approval for SHA-256 `5ba12f1b9488acda8755fa57f7c38fe0dc2eeccd6d6b17e49e819556dd2d249b`, recorded `2026-12-01T06:25:47Z`. Its plan received a separate actual owner approval for SHA-256 `8738aed76b22193288283864c3ec8f25190ec59cd056248fa4fc51349b475e91`, recorded `2026-12-01T06:58:03Z`. Actual owner messages, exact artifact bytes and frozen snapshots were compared; preflight preceded feature edits. The fixture reached FINAL_REPORT with `outcome: null`, so it is **not formally closed**. See `evidence/ux-b-replacement-progress.md` and `evidence/ux-b-replacement-independent-audit.md`.

## Technical result

UX-A passed 4/4 unit and 4/4 targeted runtime checks, and its fixture audit was GO. Replacement UX-B passed 18/18 unit tests on Python 3.13.2, including four unchanged online tests; its 37-file privacy scan found zero issues. Source fingerprint: `c77a96c08a`. Independent read-only audit was GO for its bounded candidate and evidence handoff, not parent completion. The implementation covers immediate offline visibility, durable pending changes after restart, idempotent lost-acknowledgment retry, permanent unavailability reconciliation, preservation of unrelated favorites and existing online behavior.

The parent source remained unchanged; its refreshed 243/243 unit check is tied to fingerprint `1eead6dee6`. The refreshed official parent privacy check scanned 254 files with no findings. Record consistency passed. Neither fixture validation nor the parent unit suite proves live backend/device behavior.

## Six measurement groups

The original UX-A values remain in `evidence/metric-recount.md`. The **replacement** UX-B values are detailed in `evidence/ux-b-replacement-metric-recount.md`. Original unauthorized UX-B values are separate.

| Group | Replacement UX-B observation and evidence label |
|---|---|
| Interactions | Full user/assistant turn totals **Unavailable**: no complete durable turn ledger. Invocation, first finding, two owner approvals and spec/plan handoffs are observed subsets. |
| Commands | Full workflow and other-command totals **Unavailable**: state history is not an invocation log. **Measured:** 32 history events, including five check events, three preflights and five step events. No distinct-command total is inferred. |
| Approvals | **Measured:** two genuine hash-bound owner approvals, one for the spec and one for the plan, before preflight and implementation. Full approval-request turn count **Unavailable**. |
| Questions | **Observed:** one consequential latest-desired-membership versus replay-every-tap decision in the first finding. Full distinct-question total **Unavailable** without a full turn ledger. Two earlier owner product decisions conveyed during revision were not newly asked by this agent. |
| Time to first useful result | **Estimated upper bound:** about 21 seconds, from launch around `06:06:06Z` to qualifying delivery before `06:06:27Z`; exact raw-turn timestamps **Unavailable**. Task creation `06:06:23Z` to FINAL_REPORT `07:01:17Z` is a separate measured 54:54 wall interval with owner waits, not active effort. |
| Record overhead | **Measured at active FINAL_REPORT stop:** nine task files, 62,454 raw bytes and 6,885 Markdown whitespace tokens, including scaffolding, state and approval snapshots. Recount if records change or fixture closes. |

UX-A's first useful result was measured at 53.334 seconds. Direct comparison with the replacement's estimated bound is limited by different agent runtimes, incomplete interaction capture and curated fixture composition. No usability target, product improvement, competitive superiority or production delivery speed is claimed.

## Findings and limitations

F-1 is an owner-accepted procedural deviation: original 29-file seeds did not copy the whole 225-file source tree. Replacement 28-file seed retained semantic inputs and removed bytecode. F-2 was independently reassessed: the approved specification permits justified Unavailable totals; incomplete command coverage alone does not fail AC-3. F-3 remains Deferred for original missing bootstrap transcript and bytecode. F-4 remains a Critical finding for the original UX-B approval-source failure. A valid replacement does not resolve the separate product-level authenticity risk considered under TD-19.

The replacement used a fresh agent context, but shared-host filesystem permissions did not technically deny reads of sibling evidence. The agent reported no prior-solution read; no full command trace proves the absence of every read. No evidence of actual contamination was found. Python 3.9, live mobile UI, remote backend and cross-device conflict resolution were not validated in this candidate. These limits accompany any baseline interpretation.

## Pending review and hold

The independent parent auditor accepted AC-2, AC-3 and the edge-case evidence for the **bounded valid pair**. F-4 remains Critical/Open for the original unauthorized run; replacement eligibility does not erase the violation or TD-19 risk. The owner must decide its formal disposition before the engine will permit FINAL_REPORT. F1.7.1 stays in AUDIT and open. F1.7.3 stays isolated with DEP-3 Blocking until owner review of the baseline and separate integration authorization. No production source, roadmap, installed engine, commit, push or release is changed here.
