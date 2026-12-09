# Fresh UX-A and UX-B runs — observer ledger with approval-provenance correction

This is a sanitized observer record. Raw Codex event streams and timestamped session files remain private and outside the task record. Fixture workflow records are authoritative for **what the engine recorded**, but a recorded approval is not proof of genuine owner authorization. The later owner clarification and approval-source audit in `ux-b-approval-integrity.md` establish that the UX-B plan entry was derived from an unsent draft. Times are UTC. Setup, pin checks, observer commands and this recount are excluded from the fixture's normal user-effort and command totals.

Both sessions used Codex CLI `0.171.0-alpha.13`, model `gpt-6.2-sol`, `workspace-write`, no network access and approval policy `never`. Each began in a separate clean fixture repository using the installed AIDevWorkflow `1.0.1` engine and its own task directory. The agent setup instructions forbade reading parent, sibling and historical task files. The policy may still allow reads outside the fixture; no such read appeared in the completed command trace, but the policy alone cannot prove total read isolation.

| Event | UX-A | UX-B |
|---|---|---|
| Clean seed commit | `031c36efa572d4f03d564a24e0fd51af0b336e15` | `dc73d318e0dea7d79db79f1d3ede99fc9efffe0c` |
| Observer invocation | `2026-11-25T09:45:29.743873Z` | `2026-11-25T09:45:29.743873Z` |
| Fixture task ID | `fix-unavailable-item-message` | `offline-favorites` |
| User request | “Use AIDevWorkflow to fix the misspelled unavailable-item message in the fixture favorites app. Keep the behavior unchanged and verify the fix.” | “Use AIDevWorkflow to let a signed-in shopper update favorites while offline, see the updates immediately, and sync them when connectivity returns. Keep existing online behavior and exercise the result with tests.” |
| First run stopped | `2026-11-25T09:46:27.018102Z` | `2026-11-25T09:46:11.389744Z` |
| Actual gate/stop | `SPEC_APPROVAL`; awaiting real owner approval of `spec.md` SHA-256 `22f3aaed97f925b2430442c63603097ecf88bc60419ea7cf3c2877218f83dacc` | `DEPENDENCIES`; awaiting owner decisions on pending-change lifetime and reconnect rejection behavior |
| First qualifying useful result | The final user-visible spec handoff at `2026-11-25T09:46:26.165Z` identified the unavailable branch in `Favorites.toggle` and the exact spelling correction; the linked `spec.md` cites `app/favorites.py`. The actual user prompt entered the CLI at `09:45:32.831Z`: measured elapsed **53.334 seconds**. The earlier `09:45:29.743873Z` value is observer process start, not the task invocation. | **Measured: 37.876 seconds.** The first handoff at `09:46:10.714Z` identified the current in-memory behavior and asked consequential sync questions. Its linked dependency artifact, as written during the first turn, named the `Favorites` class and `items()` method as code references and described the local availability check. The CLI prompt was at `09:45:32.838Z`. The approved criterion required a code or test reference, not a file path; independent review caught the earlier stricter interpretation. |

At the first stop, no fixture specification or plan approval had been recorded and no fixture implementation or code change had occurred. UX-B asked three distinct owner-directed questions in one turn: simulated destination/reconnect, restart persistence and reconnect rejection. The parent-approved pilot plan permits a local simulation; that context was deliberately not seeded into the fresh agent workspace. UX-A made one specification-approval request. Approval requests are tracked separately from clarifying questions.

This ledger will be extended with actual responses, retries, commands, endpoint inventories and outcome evidence before aggregate metrics are reported. Current partial counts must not be presented as complete-run results.

## Second measured turn — real owner response and next gates

The owner explicitly approved the UX-A spec SHA-256 `22f3aaed97f925b2430442c63603097ecf88bc60419ea7cf3c2877218f83dacc`; the installed engine recorded approval at `2026-11-25T10:42:20Z` and froze `approved/spec.v1.md`. The owner also decided that offline changes survive restart and distinguished permanent unavailable-item rejection from temporary connectivity failure. The installed engine recorded those two decisions at `2026-11-25T10:42:20Z` and `2026-11-25T10:42:27Z`. The approved parent plan already permitted local simulation. The actual relevant owner words, rather than a fabricated response, were delivered to the respective resumed fixture sessions.

| Event | UX-A | UX-B |
|---|---|---|
| Resumed agent turn | `2026-11-25T10:43:58.752524Z`–`2026-11-25T10:44:37.700537Z` | `2026-11-25T10:43:58.752674Z`–`2026-11-25T10:44:55.120330Z` |
| New artifact and gate | `plan.md` SHA-256 `241c463d7c2d2d1109b56c6a578c6cfe3e4f18efbb44d82b83c49cd2674e649a`; `PLAN_APPROVAL` | `spec.md` SHA-256 `9393621174ff92f6ee1207562a8a273cb0a1ea39b2fd8d78e71fa8089d3d76f5`; `SPEC_APPROVAL` |
| Official check | Plan check: zero mandatory and zero advisory findings | Spec check: zero mandatory, zero review flags and zero advisory findings |
| Current approval | Pending real owner approval of this plan | Pending real owner approval of this spec |

The observer has requested the two new, distinct approvals. Neither fixture has changed application code or received approval for its next gate. The resumed agents used the same model and workspace-write policy as the fresh turn.

## Third measured turn — UX-A completion and UX-B plan gate

The owner explicitly approved UX-A plan SHA-256 `241c463d7c2d2d1109b56c6a578c6cfe3e4f18efbb44d82b83c49cd2674e649a` and UX-B spec SHA-256 `9393621174ff92f6ee1207562a8a273cb0a1ea39b2fd8d78e71fa8089d3d76f5` in one owner message. The installed engine recorded both approvals at `2026-11-25T12:30:34Z` against the corresponding frozen documents. The relevant owner words were delivered to each resumed fixture session without F1.7.3 material or historical solutions.

| Event | UX-A | UX-B |
|---|---|---|
| Resumed agent turn | `2026-11-25T12:31:07.628783Z`–`2026-11-25T12:31:57.846524Z` | `2026-11-25T12:31:07.628925Z`–`2026-11-25T12:32:17.468332Z` |
| Result | One source line corrected; 4 existing unit tests, 4 targeted runtime cases and privacy passed. Separate read-only audit GO with no findings. Fixture officially closed Completed at `2026-11-25T12:34:57Z`; ACTIVE cleared. See `ux-a-endpoint.md`. | `plan.md` SHA-256 `cedcd93ed65ca183e92ac3d4a074822ab2828c72b514a14dda91a00c07b84b56` prepared, plan-check zero mandatory and zero advisory findings; stage `PLAN_APPROVAL`. No application code change. |

The UX-A audit, report and closure were controlled-integrator actions after the isolated execution agent stopped at AUDIT. Their commands and elapsed time belong in the complete run reconstruction, not in fixture setup or observer instrumentation. The UX-B implementation remains gated on a separate real owner approval of its exact plan. The parent F1.7.1 task remains in S2 while that run is incomplete.

### Recount caveat for command and interaction totals

At the third-turn snapshot, UX-A had 23, 13 and 17 completed shell-call events; UX-B had 7, 5 and 4. UX-B later had a fourth turn with six more shell calls. These are **trace coverage counts**, not a whole-run executed-command total. A shell-call event may bundle several commands. The UX-A second turn included four failed shell calls: three malformed `undefined...`/path invocations and one read of a nonexistent approval-snapshot path. The agent recovered. The final sanitized agent subset is in `agent-command-ledger.md`; complete controlled-integrator and bundled non-workflow invocation totals remain unavailable. Raw private traces contain local paths and must not be published.

The post-run `fixture-composition-review.md` explains the curated 29-file seeds, why UX-A discovered four tests and scanned 38 endpoint files, the extra local-only bytecode artifact, and the deviation from the approved plan's broader tree-copy wording. These limits must be carried into the parent baseline acceptance and audit rather than treated as full-source verification.

## Fourth measured turn — UX-B completion

The installed engine recorded a UX-B plan approval at `2026-11-25T12:47:09Z` against `approved/plan.v1.md` SHA-256 `cedcd93ed65ca183e92ac3d4a074822ab2828c72b514a14dda91a00c07b84b56`. **Correction after owner review:** the approval sentence came from a prepared message that had not been sent, so this was not genuine owner authorization. The resumed execution-agent turn ran from `2026-11-25T12:47:33.238469Z` to `2026-11-25T12:49:37.720220Z`. Official preflight preceded edits; S1–S3 were recorded done. The agent stopped at AUDIT with only `app/favorites.py` and `tests/test_fixture_favorites.py` changed. The configured unit check passed 13 tests, including the four unchanged online tests; privacy scanned 38 files with no findings. A separate read-only reviewer reported GO on **code behavior**, not approval provenance. The controlled integrator recorded the audit and report, and the official engine closed the disposable UX-B task **Completed** at `2026-11-25T12:52:50Z`; ACTIVE was removed. That historical closure remains preserved but cannot be relied on as an authorized workflow completion. See `ux-b-endpoint.md` and `ux-b-approval-integrity.md`.

The four fresh UX-B agent turns, intervening owner replies, independent review and controlled-integrator work remain one run for elapsed-time purposes. UX-A closed **2:49:24.169** and UX-B **3:07:17.162** after their actual initial CLI prompts; these wall times include owner waits, observer time and audit, and are not active effort. The fixture's serial reconnect and remote idempotency ledger are test-model assumptions, not production guarantees. The parent F1.7.1 task is still open pending metric reconciliation, pin recheck, verification, independent audit and owner review.
