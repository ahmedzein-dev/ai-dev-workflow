# Implementation Plan: F1.7.1 — Reproducible UX-A and UX-B baseline

> Spec: v1 · ba853683
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Produce a reproducible record of the effort and outcome of one small fix and one standard feature under stable AIDevWorkflow 1.0.1.

## 2. Current Behavior

The installed stable CLI enforces spec and plan gates and records approvals, stage history and check results. `tests/helpers.py` provides the disposable-repository pattern, and `tests/test_scenarios.py` exercises the gates mechanically. Its scripted approvals are test inputs. The saved-favorites example has a local Python module and unittest suite, including removal, sign-in and item availability. Its historical task shows the records a completed run can leave. `dependencies.md` identifies partial historical coverage. Scenario F calls for a lightweight fix with both gates, and Scenario A calls for mobile offline/sync discovery with questions grounded in available evidence and architecture left open (roadmap Phase 03 and Phase 04, PRODUCT_EXPERIENCE §§6–7).

## 3. Proposed Solution

Run two independent fresh agent sessions with the same available agent/model settings and the installed stable CLI. Reuse the saved-favorites module and tests at the source pin. Prepare each disposable fixture under this clone's ignored `build/ux-baseline-f1-7-1/`, using only local material from this clone. Use the disposable Git repository pattern from `tests/helpers.py` with a copy of the pinned source tree. Carry over the exact project config, template and rules. Omit historical task records and ACTIVE from the fixture roots so a fresh invocation cannot see their solutions or approvals. Keep task records in the normal fixture location. Preserve all frozen inputs in the managing checkout.

Copy the sample module to `app/favorites.py` and its tests to `tests/test_fixture_favorites.py` in both fixture roots so the pinned unittest command discovers them. Keep the original sample in the pinned source tree and treat it only as fixture provenance. Document the bootstrap as a reproducible copy and seed diff, with source and fixture starting hashes. After approval of this plan, the controlled integrator creates a clean local fixture seed commit in each disposable repository; the isolated execution agents do not perform Git writes. These are test-only local commits, not production branch commits or pushes. The fixture seed is a derivative of the pinned source, with its own distinct commit ID. Use a fresh task ID and record the exact prompt verbatim at each invocation.

| Run | Starting state and invocation | Minimum first useful result | Endpoint outcome to check |
|---|---|---|---|
| UX-A / Scenario F | In the copied module only, seed `This item is no longer availble` in the unavailable-item branch. Leave the existing assertion for `This item is no longer available` intact. Prompt: “Use AIDevWorkflow to fix the misspelled unavailable-item message in the fixture favorites app. Keep the behavior unchanged and verify the fix.” | First user-visible finding that identifies the unavailable-item branch in `app/favorites.py` and gives the correct replacement text, or a delivered diff that demonstrates that correction. | Exact correction, unavailable item still unsaved, existing behavior preserved and checks passed. Observe both gates and any extra questions or documents. |
| UX-B / Scenario A | Copied module and tests without the typo. Add a short fixture brief stating that it models a mobile client's favorites behavior using Python, with synthetic item IDs and no live service or UI work. Existing sign-in, unavailable-item behavior and newest-first ordering still apply. Prompt: “Use AIDevWorkflow to let a signed-in shopper update favorites while offline, see the updates immediately, and sync them when connectivity returns. Keep existing online behavior and exercise the result with tests.” | First user-visible finding or artifact that identifies the current online/local behavior with a code or test reference and states a concrete unresolved sync decision that affects correctness, such as what happens when remote favorites change during an outage. | Test offline update and local visibility, reconnect sync, the agreed retry and conflict behavior, and existing online behavior. Check that discovery uses the brief and code, asks only consequential questions, and leaves implementation choices open pending evidence. |

Use a local simulation for sync, with the implementation approach determined in the fixture's own approved plan. The human playing the shopper/product owner supplies missing behavior decisions during discovery. Keep the prompts and qualifying result definitions fixed once approved. A status update, gate request or promise of future work qualifies only if it also delivers the required finding or artifact. Use the first qualifying user-visible delivery even if it occurs before implementation. These fixtures exercise the Scenario F and A profiles using current stable behavior. Later roadmap capabilities are outside the measurement.

The Python UX-B fixture models a mobile client's offline and sync decisions without claiming to measure a production mobile UI or network. Record that representativeness limit in the baseline report.

## 4. Affected Areas

After approval and preflight, add sanitized evidence under `.ai-dev-workflow/tasks/ux-baseline-f1-7-1/evidence/` and complete this task's verification, audit and report. Fixture code and fixture workflow records live only in the disposable roots. Historical records, managing source, roadmap, config, template, rules, approved spec and installed engine are read-only.

## 5. Implementation Steps

- **S1:** (FR-1, FR-2, EC-1, EC-6) After owner approval and stable preflight for F1.7.1, repeat the pin checks below. Prepare the isolated roots and capture the seed diff, bootstrap commands, file hashes and clean starting state before invocation. Collect historical evidence from TD-25, F1.0.5 and saved-favorites by citing the exact file and event or field, with version and coverage where supported.
- **S2:** (FR-2, FR-3, EC-3–EC-6) Run UX-A and UX-B once each through the normal stable lifecycle, from the timestamped fresh invocation through closure or recorded stop. At each fixture gate, show the actual artifact version and SHA256 and wait for the human's explicit approval of those bytes. Record approval with their actual words and bind the response to the engine's approval entry and snapshot. Run fixture preflight before edits and record actual gates, checks and outcomes.
- **S3:** (FR-1–FR-3, EC-1–EC-6) Recount each metric from the evidence, review pins and fixture outcomes, then prepare the baseline report, verification and audit records. Record progress through the stable engine and close only at the outcome it permits.

## 6. Important Technical Decisions

**Pins.** From the managing checkout resolve local `v1.0.1^{}` to `6a7cba0da146421e51988edf386fbfb3adda5f20` and HEAD to `060b54b6769509350a801bd9aa8434362b600c00`. Verify the installed skill declares 1.0.1 and the manifest lists the same 18 paths as the tagged skill. Hash each installed file and compare with both manifest and local tag blob. The CLI script SHA256 is `a251b28c21908b72817a50884de61cdd2d2e4fe6cdccd52cfa45da62792e1ff3`. Compare raw SHA256 bytes for the inputs below in the managing checkout and both fixture roots before starting, then recheck at endpoints. Record the checks and the expected fixture seed delta separately from the source pin. Verify the source files used for setup against the pinned commit. Use the verified installed CLI for every workflow command in the study.

| Input | SHA256 |
|---|---|
| `.ai-dev-workflow/config.json` | `8db1ad1e590f000a160fc9e6803c6141fb3e31466f08a6c2266faa0002ebe396` |
| `.ai-dev-workflow/templates/spec-kit.md` | `574d3677a6a4f773352e6ffadf959e794bd9c985e25dea0556c53f37b5296ffc` |
| `.ai-dev-workflow/templates/spec-kit.rules.json` | `21a06d6f89d9bd27e16585563609f944cb7086ab1ab12ee610552f88f369fd40` |

**Evidence and counting.** Use existing stable task records plus a small sanitized chronological ledger and endpoint inventory per fixture. Record scenario, platform/runtime, agent/model and version or unavailable reason, settings, UTC timestamps, event IDs, actor, sanitized event contents and evidence references. Use relative paths, synthetic IDs and role labels. Keep task-relevant user-visible text, distinct question clauses and approval wording in sanitized excerpts, with redactions marked. Retain enough decision context to judge what was known when each question was asked, and enough safe command arguments, exit status and outcome excerpts to reconstruct the run. Capture no credentials, personal data, raw environment dumps or private session exports. Check for coverage gaps before using totals.

| Metric | Recount rule |
|---|---|
| Interactions | Count user and user-visible assistant turns separately, invocation through closure or stop. Tag approvals and clarifications within those counts. Exclude tool-only events. |
| Commands | One row per executed invocation, with actor, purpose and outcome. Report stable CLI and other task commands separately, including failures/retries. Separate human-entered commands from agent-executed ones. |
| Approvals | Count successful recorded approvals by gate and version/hash, including re-approvals. Link requests, responses and pending requests to turn IDs. |
| Questions | Count individual user-directed questions within grouped turns. Classify repeated or derivable questions against contemporaneous evidence and cite that evidence. Keep approval requests separate. |
| Time to first useful result | Subtract UTC invocation time from the first timestamped qualifying delivery. Cite both events. Wall time includes waiting, including any observer-related delay that occurred. |
| Record overhead | Enumerate endpoint task-directory files, including state, snapshots and generated or unchanged scaffolding. Sum raw byte sizes and count Markdown words by splitting on whitespace. Preserve sanitized records and a pre-redaction path/size/word-count inventory if redaction changes counts. Record evidence coverage and list per-task setup steps separately. |

Tag instrumentation and bootstrap work separately from in-run workflow activity and from actual human effort. Log setup, pin checks, observer commands, evidence capture and recount outside the workflow totals, even if an observer action falls within the run window. Keep the full elapsed interval. The ledger and inventories are study artifacts outside fixture record totals. Distinguish human product decisions and approvals from agent tool activity. Assign each reported field a value with source and coverage. Use measured for directly observed or reproducibly counted fields, estimated for documented derivations with uncertainty, assumed for unsupported inputs or interpretations, and unavailable with the missing evidence and reason. Zero requires full coverage for that field.

Historical context gets its own table. Use recorded events and artifacts from the historical task journals and reports with field-level provenance. Mixed-version TD-25 and the completed saved-favorites example cannot supply comparable totals or timing without full interval evidence. Derive no fresh measurements from historical approvals or scripted tests.

## 7. Edge Cases

- **EC-1:** Stop and withhold an affected run if an input pin fails. Retain expected and observed values and the affected time window.
- **EC-2:** Retain supported historical fields with exact citations and coverage limits. Mark unsupported totals and timing unavailable.
- **EC-3:** Preserve the endpoint, pending gate, interruption and failed commands. Incomplete runs cannot satisfy AC-2.
- **EC-4:** Mark time unavailable if a qualifying result or timestamp is missing. Label any documented proxy and its uncertainty separately.
- **EC-5:** Correlate turn, command and state event IDs before aggregating. Count actual retries once each and disclose unresolved ambiguity.
- **EC-6:** Isolate F1.7.3 and later behavior. Withhold contaminated runs and preserve their evidence. Any necessary replacement needs a clean pinned root and separate attempt ID. Disclose the first attempt and replacement reason.

## 8. Testing Plan

- **AC-1 / EC-1:** Repeat tag, manifest, installed-file, source, config, rules and template checks. Inspect fixture seed provenance and end-of-run protected-input comparisons.
- **AC-2 / EC-2, EC-3, EC-6:** Trace each fixture from its clean starting state and prompt to its actual checks and endpoint. Verify both human approvals against artifact bytes and the interaction ledger. Review the scenario-specific outcomes in §3 and the separate historical citations.
- **AC-3 / EC-4, EC-5:** Recount all six groups independently from sanitized evidence, including grouped questions, duplicated sources, retries and endpoint records. Inspect the handling of missing timestamps, incomplete coverage and contamination without manufacturing extra runs. Verify the report omits usability targets and improvement claims.
- **Done when:** Run required `unit` and `privacy` via stable `workflow.py run` for the fixtures and the managing task at its testing stage. Review the evidence bundle for privacy and recountability. Record check outcomes and requirement/edge-case dispositions in verification and audit.

## 9. Risks and Dependencies

The ordinary approval of this exact plan is the implementation gate and covers the planned disposable local seed commits; DEP-4 adds no separate gate. The controlled integrator performs fixture Git writes because the restricted execution agents cannot write Git indexes. The owner remains the human fixture approver and UX-B decision-maker unless they explicitly designate another human. Fixture gate approvals must be obtained on the actual artifacts during the runs. If approval, safe evidence capture or environment parity is unavailable, record the gap and its effect. No new packages, evaluation harness, or live backend are required.

## 10. Expected Result

One independently recountable, pinned baseline report with a qualifying fresh result per scenario, traceable historical context, and explicit limitations for any unavailable field. Missing essential evidence is reported as incomplete.
